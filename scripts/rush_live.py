"""Run Phase 3 predictions inside the headless office simulator."""

import csv
from datetime import datetime
from math import sqrt

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from floorcast.config import Floor, Learning, Scenario
from floorcast.forecast import MINUTE_MS, LiveForecast
from floorcast.learning import MINUTE, Counts, FloorEstimate, Forecast
from floorcast.parking import MedianParking
from floorcast.simulation import Simulation
from scripts.rush_forecast import (
    DATA,
    END,
    FLOORS,
    START,
    VALID,
    WEEK,
    features,
    fit,
    read_minutes,
)


def forecast(counts: np.ndarray) -> Forecast:
    total = float(counts.sum())
    if total <= 0 or not np.isfinite(total) or (counts < 0).any():
        raise ValueError("Invalid expected counts")
    # Poisson per-minute count spread and one-call categorical spread.
    floors = tuple(
        FloorEstimate(i, p, sqrt(p * (1 - p)))
        for i, p in enumerate((counts / total).tolist())
    )
    return Forecast("ready", False, total / 5, sqrt(total / 5), floors)


class RushForecast(LiveForecast):
    """A fixed estimator with rolling five-minute observations in local time."""

    def __init__(
        self,
        floors: tuple[Floor, ...],
        start: datetime,
        history: np.ndarray,
        estimator: HistGradientBoostingRegressor | None,
    ):
        super().__init__(
            floors, Learning(version="demand-v2"), start, category="office"
        )
        if tuple(self.indices) != tuple(range(FLOORS)):
            raise ValueError("Expected the study office floors")
        issue = len(history)
        if (
            not VALID <= issue < END
            or start != START.replace(tzinfo=None) + issue * 5 * MINUTE
        ):
            raise ValueError("Require only pre-run history and a held-out bin boundary")
        if (
            history.shape != (issue, FLOORS)
            or history.dtype.kind not in "iu"
            or (history < 0).any()
        ):
            raise ValueError("Expected complete historical call counts")
        self.estimator = estimator
        self.bins = np.zeros((END, FLOORS), dtype=np.int64)
        self.bins[:issue] = history
        self.first = issue
        self._cached_issue = -1
        self._cached: tuple[Forecast, ...] = ()

    @property
    def issue(self) -> int:
        return self.first + self._elapsed_minutes // 5

    def _score_minute(self, counts: Counts) -> None:
        if self.issue >= END:
            raise ValueError("Outside study period")
        if not self.censored_minutes:
            prediction = self.predict()
            # Sparse weekly estimates can assign zero mass to a realized call.
            # Clip only for finite log scoring, never for parking decisions.
            shares = tuple(max(f.probability or 0.0, 1e-15) for f in prediction.floors)
            self.scores.add(
                prediction.calls_per_minute,
                None if prediction.fallback else shares,
                counts,
            )
        self.bins[self.issue] += counts

    def _project(self) -> tuple[Forecast, ...]:
        if (
            self.censored_minutes
            or not self.online
            or self._partial_gap
            or self.issue >= END
        ):
            return ()
        if self._cached_issue != self.issue:
            t = self.issue
            if self.estimator is None:
                rows = np.stack(
                    [
                        self.bins[target % WEEK : target : WEEK].mean(axis=0)
                        for target in range(t, t + 3)
                    ]
                )
            else:
                x = features(self.bins[:t], np.array([t]))
                with threadpool_limits(limits=1):
                    rows = self.estimator.predict(x).reshape(3, FLOORS)
            self._cached = tuple(
                forecast(row)
                if row.sum()
                else Forecast(
                    "cold",
                    True,
                    0.0,
                    0.0,
                    tuple(FloorEstimate(i, None, None) for i in range(FLOORS)),
                )
                for row in rows
            )
            self._cached_issue = t
        return self._cached

    def predict(self) -> Forecast:
        bins = self._project()
        if not bins:
            return Forecast(
                "cold",
                True,
                None,
                None,
                tuple(FloorEstimate(i, None, None) for i in range(FLOORS)),
            )
        return bins[0]

    def parking_outlook(self) -> tuple[Forecast, ...]:
        bins = self._project()
        if not bins:
            return ()
        # Carry the last rate through the short tail beyond the third calendar bin.
        offset = self._elapsed_minutes % 5
        return tuple(bins[min(2, (offset + i) // 5)] for i in range(15))

    def snapshot(self) -> dict:
        return {
            **super().snapshot(),
            "version": "rush-weekly" if self.estimator is None else "rush-boosted",
            "historical_calls": int(self.bins[: self.first].sum()),
        }


def main() -> None:
    scenario = Scenario.model_validate_json((DATA / "office.json").read_bytes())
    bins = read_minutes(DATA / "calls.csv").reshape(-1, 5, FLOORS).sum(axis=1)
    with threadpool_limits(limits=2):
        model = fit(bins[:VALID])
    # First held-out Monday. Queue exogenous calls only on the simulator.
    first = VALID + (17 * 60 + 50) // 5
    start = START + first * 5 * MINUTE
    horizon = 30 * MINUTE_MS
    sim = Simulation(
        building=scenario.building,
        parking=MedianParking(),
        horizon_ms=horizon,
        forecast_factory=lambda: RushForecast(
            scenario.building.floors, start.replace(tzinfo=None), bins[:first], model
        ),
    )
    with (DATA / "calls.csv").open() as stream:
        for row in csv.DictReader(stream):
            at = datetime.fromisoformat(row["timestamp"])
            ms = int((at - start).total_seconds() * 1000)
            if 0 <= ms < horizon:
                sim.request(
                    row["event_id"],
                    int(row["origin"]),
                    int(row["destination"]),
                    count=int(row["passenger_count"]),
                    at_ms=ms,
                    source="synthetic",
                )
    events = sim.advance(horizon)
    for event in events:
        if event.kind in ("parking_started", "parking_cancelled"):
            print(event.time_ms, event.car_id, event.reason)
    print(
        "Calls",
        len(sim.calls),
        "parking starts",
        sum(e.kind == "parking_started" for e in events),
    )


if __name__ == "__main__":
    main()

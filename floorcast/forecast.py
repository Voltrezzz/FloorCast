"""Observe public events and evaluate each prediction before updating its minute."""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from math import log

from .config import Floor, Learning
from .learning import MINUTE, VERSION, Counts, DemandModel, Forecast

MINUTE_MS = 60_000
HistoryRows = tuple[tuple[datetime, int], ...]


@dataclass
class Scores:
    """One-step-ahead count error and calibration of the most likely origin."""

    minutes: int = 0
    absolute_error: float = 0
    calls: int = 0
    log_loss: float = 0
    residuals: list[float] = field(default_factory=lambda: [0.0] * 10)

    def add(
        self, rate: float | None, shares: tuple[float, ...] | None, counts: Counts
    ) -> None:
        n = sum(counts)
        if rate is not None:
            self.minutes += 1
            self.absolute_error += abs(n - rate)
        if shares is not None and n:
            self.calls += n
            self.log_loss -= sum(
                c * log(p) for c, p in zip(counts, shares, strict=True) if c
            )
            top = max(range(len(shares)), key=shares.__getitem__)
            confidence = shares[top]
            self.residuals[min(int(confidence * 10), 9)] += counts[top] - n * confidence

    def score(self, forecast: Forecast, counts: Counts) -> None:
        shares = tuple(
            f.probability for f in forecast.floors if f.probability is not None
        )
        self.add(forecast.calls_per_minute, shares or None, counts)

    def summary(self) -> dict:
        return {
            "minutes": self.minutes,
            "calls": self.calls,
            "mae": self.absolute_error / self.minutes if self.minutes else None,
            "log_loss": self.log_loss / self.calls if self.calls else None,
            "calibration_error": sum(map(abs, self.residuals)) / self.calls
            if self.calls
            else None,
        }


class LiveForecast:
    """The only live inputs are elapsed time, pickup origins and observed boardings."""

    def __init__(
        self,
        floors: tuple[Floor, ...],
        settings: Learning,
        start: datetime,
        history: HistoryRows = (),
    ):
        self.model = DemandModel(floors, settings)
        self.start = start
        for at, origin in history:
            if at >= start:
                raise ValueError("Historical calls must precede the run")
            self.model.seed(at, origin)
        self.indices = {f.number: i for i, f in enumerate(floors)}
        self.pending = [0] * len(floors)
        self.boardings = self.people = 0
        self.scores = Scores()

    @property
    def minute(self) -> datetime:
        return self.start + MINUTE * self.model.exposure

    def advance(self, observed_ms: int) -> None:
        """Only the caller knows whether the demand stream was monitored."""
        while self.model.exposure < observed_ms // MINUTE_MS:
            counts = tuple(self.pending)
            at = self.minute
            self.scores.score(self.model.predict(at), counts)
            self.model.update(at, counts)
            self.pending = [0] * len(counts)

    def call(self, observed_ms: int, origin: int) -> None:
        if observed_ms < self.model.exposure * MINUTE_MS or origin not in self.indices:
            raise ValueError("Invalid or late observed call")
        self.advance(observed_ms)
        self.pending[self.indices[origin]] += 1

    def boarded(self, count: int) -> None:
        self.boardings += 1
        self.people += count

    def predict(self) -> Forecast:
        # Current partial minute informs the next origin, never the rate or score.
        return self.model.predict(self.minute, tuple(self.pending))

    def snapshot(self) -> dict:
        forecast = self.predict()
        rate = forecast.calls_per_minute
        return {
            "status": forecast.status,
            "fallback": forecast.fallback,
            "calls_per_minute": rate,
            "count_sd": forecast.count_sd,
            "floors": [asdict(f) for f in forecast.floors],
            "version": VERSION,
            "observed_calls": self.model.calls + sum(self.pending),
            "historical_calls": self.model.historical,
            "minutes": self.model.exposure,
            "shifts": self.model.shifts,
            "boarded_parties": self.boardings,
            "passengers_per_minute": rate * self.people / self.boardings
            if rate is not None and self.boardings
            else None,
            "scores": self.scores.summary(),
        }

    def checkpoint(self) -> dict:
        return {
            **self.model.parameters(),
            "pending": self.pending.copy(),
            "people": self.people,
            "boardings": self.boardings,
            "scores": asdict(self.scores),
        }

"""Paired walk-forward evaluation. Run with python -m scripts.compare_forecasts."""

import json
from collections import deque
from datetime import datetime
from statistics import mean

from floorcast.config import Building, Demand, Floor, Learning, Scenario
from floorcast.demand import generate
from floorcast.forecast import MINUTE_MS, Scores
from floorcast.learning import MINUTE, Counts, DemandModel

START = datetime(2026, 1, 5, 7)
SEEDS = (101, 211, 307)
FLOORS = tuple(
    Floor(
        number=i,
        purpose="Residential" if i else "Lobby",
        occupants=40 if i in (1, 2, 3) else 0,
    )
    for i in range(7)
)


def trace(seed: int, shifted: bool) -> list[Counts]:
    """Independent hourly replicates. Move the population upstairs in the final hour."""
    rows = []
    for hour in range(3):
        changed = shifted and hour == 2
        floors = (
            tuple(
                f.model_copy(update={"occupants": 40 if f.number >= 4 else 0})
                for f in FLOORS
            )
            if changed
            else FLOORS
        )
        demand = Demand(
            mode="automatic",
            seed=seed + hour,
            minutes=60,
            starts_at=(START + 60 * hour * MINUTE).isoformat(timespec="minutes"),
            trips_per_person_hour=1.8 if changed else 1.0,
        )
        bins = [[0] * len(floors) for _ in range(60)]
        for event in generate(
            Scenario(building=Building(floors=floors), demand=demand)
        ):
            bins[event.time_ms // MINUTE_MS][event.origin] += 1
        rows.extend(map(tuple, bins))
    return rows


def evaluate(rows: list[Counts]) -> dict:
    models = {
        name: DemandModel(FLOORS, Learning(cold_start=name))
        for name in ("pure", "prior")
    }
    recent = deque(maxlen=5)
    cumulative = [0] * len(FLOORS)
    scores = {
        stage: {name: Scores() for name in (*models, "expanding", "recent")}
        for stage in ("cold", "validation", "test")
    }
    uniform = (1 / len(FLOORS),) * len(FLOORS)
    for i, counts in enumerate(rows):
        at = START + i * MINUTE
        stage = (
            "cold"
            if i < 10
            else "validation"
            if 60 <= i < 120
            else "test"
            if i >= 120
            else None
        )
        if stage:
            for name, model in models.items():
                forecast = model.predict(at)
                shares = tuple(
                    f.probability for f in forecast.floors if f.probability is not None
                )
                # Charge cold abstentions the same zero-count/uniform rule for all.
                scores[stage][name].add(
                    forecast.calls_per_minute or 0, shares or uniform, counts
                )
            window = [sum(row[k] for row in recent) for k in range(len(FLOORS))]
            for name, bins, n in (
                ("expanding", cumulative, i),
                ("recent", window, len(recent)),
            ):
                total = sum(bins)
                shares = tuple((v + 0.5) / (total + 0.5 * len(bins)) for v in bins)
                scores[stage][name].add(total / n if n else 0, shares, counts)
        # Update only after every method has been scored.
        for model in models.values():
            model.update(at, counts)
        recent.append(counts)
        for k, n in enumerate(counts):
            cumulative[k] += n
    return {
        stage: {name: s.summary() for name, s in group.items()}
        for stage, group in scores.items()
    }


def compare() -> dict:
    report = {}
    for scenario in ("stable", "shift"):
        runs = [evaluate(trace(seed, scenario == "shift")) for seed in SEEDS]
        report[scenario] = {}
        for stage in runs[0]:
            report[scenario][stage] = {
                name: {
                    key: round(mean(r[stage][name][key] for r in runs), 5)
                    for key in ("mae", "log_loss", "calibration_error")
                }
                for name in runs[0][stage]
            }
    return report


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))

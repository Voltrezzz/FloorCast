"""Offline chronological comparison of cumulative call-count forecasts."""

from dataclasses import dataclass
from datetime import timedelta
from math import ceil, sqrt
from statistics import mean

from .config import Scenario
from .learning import MINUTE, Counts, DemandModel

HORIZONS = (1, 5, 15)
MODELS = ("floorcast", "weekly", "ewma")
SPLITS = ("validation", "calibration", "test")
HISTORY = 4
WEEKS = HISTORY + len(SPLITS)
Window = list[Counts | None]


@dataclass(frozen=True)
class Score:
    forecast: float
    actual: int
    fallback: bool = False

    @property
    def error(self) -> float:
        return self.forecast - self.actual


def total(block: Window) -> int | None:
    if None in block:
        return None
    return sum(sum(row) for row in block if row is not None)


def radius_rank(n: int) -> int:
    return ceil(9 * (n + 1) / 10)


def radius(scores: list[Score]) -> float | None:
    """Finite-sample 90% absolute-error quantile, without interpolation."""
    rank = radius_rank(len(scores))
    if rank > len(scores):
        return None
    return sorted(abs(s.error) for s in scores)[rank - 1]


def metrics(scores: list[Score], margin: float | None = None) -> dict:
    result = {
        "blocks": len(scores),
        "fallback_blocks": sum(s.fallback for s in scores),
        "mae": mean(abs(s.error) for s in scores) if scores else None,
        "bias": mean(s.error for s in scores) if scores else None,
        "rmse": sqrt(mean(s.error**2 for s in scores)) if scores else None,
        "radius": margin,
        "coverage": None,
        "mean_width": None,
    }
    if scores and margin is not None:
        result["coverage"] = mean(abs(s.error) <= margin for s in scores)
        result["mean_width"] = mean(margin + min(margin, s.forecast) for s in scores)
    return result


def evaluate(scenario: Scenario, windows: list[Window]) -> dict:
    length = scenario.demand.minutes
    if len(windows) != WEEKS or any(len(w) != length for w in windows):
        raise ValueError("Expected seven matching observation windows")
    if length % max(HORIZONS):
        raise ValueError("Window length must be divisible by 15 minutes")
    exposure = [sum(row is not None for row in w) for w in windows]
    if not sum(exposure[:HISTORY]):
        raise ValueError("No observed history")
    model = DemandModel(
        scenario.building.floors, scenario.learning, category=scenario.building.category
    )
    recent = None
    scores: dict[tuple[str, int, str], list[Score]] = {
        (split, span, name): []
        for split in SPLITS
        for span in HORIZONS
        for name in MODELS
    }
    for week, window in enumerate(windows):
        start = scenario.demand.start() + timedelta(weeks=week)
        for i, row in enumerate(window):
            at = start + MINUTE * i
            if week >= HISTORY:
                split = SPLITS[week - HISTORY]
                assert recent is not None
                spans = [span for span in HORIZONS if i % span == 0]
                rates = [
                    model.predict(at + MINUTE * j).calls_per_minute
                    for j in range(max(spans))
                ]
                if None in rates:
                    raise ValueError("Missing rate after observed history")
                for span in spans:
                    base = sum(rates[:span])
                    history = [
                        total(w[i : i + span]) for w in windows[week - HISTORY : week]
                    ]
                    available = [v for v in history if v is not None]
                    fallback = len(available) != HISTORY
                    forecasts = {
                        "floorcast": base,
                        "weekly": base if fallback else mean(available),
                        "ewma": recent * span,
                    }
                    actual = total(window[i : i + span])
                    if actual is not None:
                        for name, predicted in forecasts.items():
                            scores[split, span, name].append(
                                Score(predicted, actual, name == "weekly" and fallback)
                            )
            model.update(at, row)
            if row is not None:
                recent = sum(row) if recent is None else 0.15 * sum(row) + 0.85 * recent

    horizons = {}
    for span in HORIZONS:
        validation = {
            name: metrics(scores["validation", span, name]) for name in MODELS
        }
        winner = None
        if validation["floorcast"]["blocks"]:
            winner = min(MODELS, key=lambda name: validation[name]["mae"])
        calibration = {name: scores["calibration", span, name] for name in MODELS}
        horizons[str(span)] = {
            "possible_blocks_per_split": length // span,
            "validation": validation,
            "selected": winner,
            "calibration": {name: metrics(rows) for name, rows in calibration.items()},
            "test": {
                name: metrics(scores["test", span, name], radius(calibration[name]))
                for name in MODELS
            },
        }
    return {"observed_minutes": exposure, "horizons": horizons}

"""Idle-car planning over public forecasts and projected fleet positions."""

from dataclasses import dataclass
from math import expm1

from .config import Parking
from .learning import Forecast


@dataclass(frozen=True)
class Position:
    id: str
    floor: int
    floor_ms: int
    stops: tuple[int, ...]
    group: str

    def travel(self, target: int) -> int:
        return abs(target - self.floor) * self.floor_ms


@dataclass(frozen=True)
class Decision:
    target: int | None
    reason: str
    saving_ms: float = 0
    cost_ms: float = 0


@dataclass
class Standby:
    """An observation interval and any resulting empty journey."""

    since_ms: int | None = None
    deadline_ms: int | None = None
    generation: int = 0
    target: int | None = None
    previous: int | None = None
    cooldown_until: int = 0
    reason: str | None = None

    def clear(self) -> None:
        self.generation += 1
        self.deadline_ms = self.since_ms = self.target = None
        self.reason = None

    def status(self) -> dict:
        return {
            "since_ms": self.since_ms,
            "deadline_ms": self.deadline_ms,
            "target": self.target,
            "reason": self.reason,
        }


def _ready(forecast: Forecast | None) -> bool:
    return bool(
        forecast
        and forecast.status == "ready"
        and not forecast.fallback
        and forecast.calls_per_minute
        and forecast.calls_per_minute > 0
        and forecast.floors
        and all(f.probability is not None and f.sd is not None for f in forecast.floors)
    )


def delay_ms(
    settings: Parking,
    car: Position,
    forecast: Forecast | None,
    free: int,
    available: int,
    waiting: int,
    mean_gap_ms: float | None,
) -> int:
    """Choose once at idle entry. Hour-of-week effects enter through the forecast."""
    if settings.policy == "immediate":
        return 0
    base = settings.idle_seconds * 1000
    if settings.policy != "adaptive" or not _ready(forecast):
        return base
    assert forecast is not None
    peak = max(
        (f for f in forecast.floors if f.number in car.stops),
        key=lambda f: f.probability,
        default=None,
    )
    if peak is None:
        return base
    interval = 60_000 / forecast.calls_per_minute
    if mean_gap_ms is not None:
        interval = (interval + mean_gap_ms) / 2
    # Relative to one expected call per free car in the default interval.
    # Damp the response with a square root, and move less readily when the
    # peak is uncertain, capacity is scarce, or repositioning is expensive.
    pressure = (interval * free / base) ** 0.5
    scarcity = (available - free + waiting) / available
    uncertainty = 2 * peak.sd
    cost = car.travel(peak.number) * settings.move_cost
    delay = base * pressure * (1 + scarcity + uncertainty) + cost
    return max(
        settings.min_seconds * 1000, min(round(delay), settings.max_seconds * 1000)
    )


def choose(
    settings: Parking,
    car: Position,
    fleet: tuple[Position, ...],
    forecast: Forecast | None,
    previous: int | None,
) -> Decision:
    """Greedy marginal improvement in the group's next-minute pickup coverage."""
    if settings.policy == "last":
        return Decision(None, "Last landing")
    if settings.policy == "lobby":
        if 0 not in car.stops:
            return Decision(None, "Lobby inaccessible")
        return Decision(
            0 if car.floor else None, "Return to L0" if car.floor else "Already at L0"
        )
    if not _ready(forecast):
        status = forecast.status if forecast else "unavailable"
        return Decision(None, f"Hold · forecast {status} · insufficient evidence")
    assert forecast is not None
    others = [c for c in fleet if c.id != car.id and c.group == car.group]
    reserved = {c.floor for c in others}
    # Only compare origins this car can serve. Other idle cars (including
    # those already repositioning) cover them from their projected landings.
    coverage = []
    for f in forecast.floors:
        if f.number in car.stops:
            alternative = min(
                (c.travel(f.number) for c in others if f.number in c.stops),
                default=float("inf"),
            )
            coverage.append((f, min(car.travel(f.number), alternative), alternative))
    if not coverage:
        return Decision(None, "Hold · no permitted pickup origins")
    peak = max((f for f, _, _ in coverage), key=lambda f: f.probability)
    chance = -expm1(-forecast.calls_per_minute)
    best = None
    for target in car.stops:
        if target == car.floor or target in reserved:
            continue
        mean = uncertainty = 0.0
        for f, before, other in coverage:
            after = min(other, abs(target - f.number) * car.floor_ms)
            mean += f.probability * (before - after)
            uncertainty += f.sd * abs(before - after)
        saving = chance * (mean - uncertainty)
        cost = settings.move_cost * car.travel(target)
        margin = settings.min_benefit_ms + (
            settings.hysteresis_ms if target == previous else 0
        )
        score = saving - cost - margin
        if best is None or score > best[0]:
            best = (score, target, saving, cost, margin, uncertainty)
    if best is None:
        return Decision(None, "Hold · no uncovered permitted target")
    score, target, saving, cost, margin, uncertainty = best
    action = "Move" if score > 0 else "Hold"
    reason = (
        f"{action} · L{car.floor} → L{target} · {forecast.calls_per_minute:.2f} calls/min"
        f" · peak L{peak.number} {peak.probability:.1%} (SD {peak.sd:.1%})"
        f" · uncertainty allowance {chance * uncertainty:.0f} ms · adjusted saving {saving:.0f} ms"
        f" · cost {cost:.0f} ms + margin {margin} ms"
    )
    return Decision(target if score > 0 else None, reason, saving, cost)

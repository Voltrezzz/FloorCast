"""Idle-car planning over public forecasts and projected fleet positions."""

from dataclasses import dataclass, field
from functools import lru_cache
from itertools import product
from math import expm1, isclose, isfinite, log1p
from typing import Literal

from .config import Parking
from .learning import Forecast


@dataclass(frozen=True)
class Position:
    id: str
    floor: int
    floor_ms: int
    stops: tuple[int, ...]
    group: str
    available_ms: int = 0

    def travel(self, target: int) -> int:
        return abs(target - self.floor) * self.floor_ms


@dataclass(frozen=True)
class Decision:
    target: int | None
    reason: str
    saving_ms: float = 0
    cost_ms: float = 0
    gate: str | None = None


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


def _usable_projection(f: Forecast) -> bool:
    """Allow a subset of origin floors, but never double-count probability."""
    if not _ready(f) or f.count_sd is None:
        return False
    if not isfinite(f.count_sd) or f.count_sd < 0 or not isfinite(f.calls_per_minute):
        return False
    if len({floor.number for floor in f.floors}) != len(f.floors):
        return False
    if any(
        not 0 <= floor.probability <= 1 or not 0 <= floor.sd <= 1 for floor in f.floors
    ):
        return False
    mass = sum(floor.probability for floor in f.floors)
    return mass <= 1 or isclose(mass, 1)


def arrival_chance(rate: float, count_sd: float, scale: float = 1.0) -> float:
    """Probability of at least one call under the model's Gamma-Poisson law."""
    # Predictive count variance = mean + uncertainty in the underlying rate.
    # With no estimated excess variance the limit is the ordinary Poisson law.
    if rate <= 0:
        return 0.0
    dispersion = scale * max(0.0, count_sd * count_sd - rate) / rate
    if not isfinite(dispersion):
        return 0.0
    if dispersion == 0:
        return -expm1(-rate)
    return -expm1(-rate * (log1p(dispersion) / dispersion))


def choose_horizon(
    settings: Parking,
    car: Position,
    fleet: tuple[Position, ...],
    outlook: tuple[Forecast, ...],
    previous: int | None,
) -> Decision:
    """Compare conservative savings in disjoint 1, 4 and 10 minute bands."""
    if len(outlook) != 15 or not all(_usable_projection(f) for f in outlook):
        return Decision(None, "Hold · insufficient forecast evidence", gate="evidence")
    others = [c for c in fleet if c.id != car.id and c.group == car.group]
    reserved = {c.floor for c in others if c.available_ms == 0}
    hold = "Hold · travel costs exceed forecast savings"
    targets = [t for t in car.stops if t != car.floor and t not in reserved]
    if not targets:
        return Decision(None, hold, gate="no_target")
    if settings.horizon_version == "horizon-v2":
        chances = [arrival_chance(f.calls_per_minute, f.count_sd) for f in outlook]
    else:
        chances = [-expm1(-max(0, f.calls_per_minute - f.count_sd)) for f in outlook]
    if not any(chances):
        return Decision(None, hold, gate="zero_rate")
    best = Decision(None, hold, gate="nonpositive_saving")
    best_score = 0.0
    # Prefer near-term service. Give each band a fixed share of the score.
    bands = ((0, 1, 0.5), (1, 5, 0.3), (5, 15, 0.2))
    for target in targets:
        travel = car.travel(target)
        cost = travel * settings.move_cost
        saving = 0.0
        for start, stop, weight in bands:
            for minute, forecast in enumerate(outlook[start:stop], start):
                arrival_ms = 60_000 * minute + 30_000
                chance = chances[minute]
                expected = 0.0
                for floor in forecast.floors:
                    if floor.number not in car.stops or floor.probability is None:
                        continue
                    alternative = min(
                        (
                            c.travel(floor.number) + max(0, c.available_ms - arrival_ms)
                            for c in others
                            if floor.number in c.stops
                        ),
                        default=float("inf"),
                    )
                    before = min(car.travel(floor.number), alternative)
                    after = min(
                        abs(target - floor.number) * car.floor_ms
                        + max(0, travel - arrival_ms),
                        alternative,
                    )
                    delta = before - after
                    expected += floor.probability * delta - (floor.sd or 0) * abs(delta)
                saving += weight * chance * expected / (stop - start)
        score = saving - cost - settings.min_benefit_ms
        if target == previous:
            score -= settings.hysteresis_ms
        if saving > 0 and best.gate == "nonpositive_saving":
            best = Decision(None, hold, gate="margin")
        if score > best_score:
            best_score = score
            best = Decision(
                target,
                f"Move · L{car.floor} → L{target} · 1/5/15 min saving {saving:.0f} ms · cost {cost:.0f} ms",
                saving,
                cost,
                gate="move",
            )
    return best


@dataclass(frozen=True)
class MedianParking:
    """Headless study only. Keep the interactive API policy set unchanged."""

    policy: Literal["median"] = field(default="median", init=False)
    cooldown_seconds: int = field(default=120, init=False)

    def plan(
        self,
        now: int,
        car: Position,
        fleet: tuple[Position, ...],
        fixed: frozenset[str],
        outlook: tuple[Forecast, ...],
        until_bin_ms: int,
        remaining_ms: int,
    ) -> tuple[Decision, int]:
        return choose_placement(car, fleet, fixed, outlook, until_bin_ms, remaining_ms)


@lru_cache(maxsize=128)
def placement(
    fleet: tuple[Position, ...],
    demand: tuple[tuple[int, float], ...],
    fixed: frozenset[str] = frozenset(),
) -> tuple[int, ...]:
    """Exact constrained discrete p-median for the small study fleet."""
    choices = [
        (car.floor,) if car.id in fixed else tuple(sorted(set(car.stops) | {car.floor}))
        for car in fleet
    ]
    covered = []
    for floor, weight in demand:
        eligible = [i for i, car in enumerate(fleet) if floor in car.stops]
        if weight > 0 and eligible:
            covered.append((floor, weight, eligible))

    def objective(targets: tuple[int, ...]) -> tuple[float, int]:
        distance = sum(
            weight * min(abs(floor - targets[i]) for i in eligible)
            for floor, weight, eligible in covered
        )
        travel = sum(c.travel(t) for c, t in zip(fleet, targets, strict=True))
        return round(distance, 12), travel

    return min(product(*choices), key=objective)


REVIEW_MS = 30_000
MARGIN_MS = 5_000


def choose_placement(
    car: Position,
    fleet: tuple[Position, ...],
    fixed: frozenset[str],
    outlook: tuple[Forecast, ...],
    until_bin_ms: int,
    remaining_ms: int,
) -> tuple[Decision, int]:
    """Use the upcoming bin near its departure window, otherwise the current bin."""
    review = min(REVIEW_MS, until_bin_ms)
    if not outlook:
        return Decision(None, "Hold · no forecast"), review
    longest = max((c.travel(t) for c in fleet for t in c.stops), default=0)
    upcoming = until_bin_ms <= longest + REVIEW_MS + MARGIN_MS
    lead = (until_bin_ms + 59_999) // 60_000 if upcoming else 0
    if lead >= len(outlook) or (upcoming and until_bin_ms >= remaining_ms):
        return Decision(None, "Hold · outside forecast window"), review
    forecast = outlook[lead]
    rate = forecast.calls_per_minute
    if forecast.fallback or rate is None or not isfinite(rate) or rate * 5 < 1:
        return Decision(
            None, "Hold · fewer than one expected call or unavailable feed"
        ), review
    demand = tuple((f.number, f.probability or 0.0) for f in forecast.floors)
    target = placement(fleet, demand, fixed)[fleet.index(car)]
    if target == car.floor:
        return Decision(None, "Hold · already covering forecast demand"), review
    travel = car.travel(target)
    delay = until_bin_ms - travel - MARGIN_MS if upcoming else 0
    if delay > 0:
        return Decision(None, f"Hold · L{target} departure in {delay / 1000:g} s"), min(
            review, delay
        )
    if travel >= remaining_ms or (not upcoming and travel >= until_bin_ms):
        return Decision(None, "Hold · too little time to arrive"), review
    window = "next" if upcoming else "current"
    return Decision(
        target,
        f"Fleet median L{target} · {rate * 5:.2f} calls expected in {window} 5 min bin · {travel / 1000:g} s travel",
    ), review

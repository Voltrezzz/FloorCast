"""Causal, per-building statistical forecasts from observable call origins."""

from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from math import sqrt
from typing import Literal

from .config import Category, Floor, Learning

VERSION = "demand-v1"
MINUTE = timedelta(minutes=1)
Counts = tuple[int, ...]
WINDOW = 5  # Compare adjacent five-minute blocks.
MIN_CALLS = 10  # Avoid declaring a changed distribution from isolated calls.


@dataclass(frozen=True)
class FloorEstimate:
    number: int
    probability: float | None
    sd: float | None


@dataclass(frozen=True)
class Forecast:
    status: Literal["cold", "prior", "learning", "ready", "drift"]
    fallback: bool
    calls_per_minute: float | None
    count_sd: float | None
    floors: tuple[FloorEstimate, ...]


@dataclass
class Slot:
    origins: list[float]
    calls: float = 0
    exposure: float = 0


def _slot(at: datetime) -> int:
    return at.weekday() * 24 + at.hour


def _weight(source: int, target: int) -> float:
    """Pool sparse hours without counting any observation twice."""
    if source == target:
        return 1
    if source % 24 != target % 24:
        return 0.1
    same_day_type = (source // 24 < 5) == (target // 24 < 5)
    return 0.75 if same_day_type else 0.25


def _prior(
    floors: tuple[Floor, ...],
    at: datetime,
    strength: float,
    category: Category = "residential",
) -> list[float]:
    """Purpose-based assumptions, independent of demand generator parameters."""
    evening = at.weekday() < 5 and 16 <= at.hour < 20
    weights = []
    for floor in floors:
        entrance = floor.purpose.casefold() in {"lobby", "parking", "reception"}
        # Diminishing occupancy effect, with a return-home bias at entrances.
        base = sqrt(1 + floor.occupants)
        if category == "residential":
            weights.append(base + (8 if evening else 1) if entrance else base)
            continue
        # Weak calendar biases are independent of the configured traffic windows.
        purpose = floor.purpose.casefold()
        peak = False
        if category in ("office", "education") and at.weekday() < 5:
            peak = (entrance and 7 <= at.hour < 10) or (
                purpose in {"workspace", "classroom"}
                and (11 <= at.hour < 13 or 16 <= at.hour < 20)
            )
        elif category == "hospital":
            peak = purpose in {"emergency department", "hospital ward"}
        elif category == "mall":
            peak = purpose == "retail" and at.weekday() >= 5
        elif category == "hotel":
            peak = purpose == "hotel rooms" and 6 <= at.hour < 11
        weights.append(base * (2 if peak else 1))
    total = sum(weights)
    return [strength * w / total for w in weights]


def _shift(recent: deque[tuple[datetime, Counts]]) -> bool:
    if len(recent) < 2 * WINDOW:
        return False
    counts = [c for _, c in recent]
    left = [sum(col) for col in zip(*counts[:WINDOW], strict=True)]
    right = [sum(col) for col in zip(*counts[WINDOW:], strict=True)]
    a, b = sum(left), sum(right)
    # Equal exposure Poisson difference, then total variation of origin shares.
    if abs(a - b) > 3 * sqrt(a + b):
        return True
    if min(a, b) < MIN_CALLS:
        return False
    return sum(abs(x / a - y / b) for x, y in zip(left, right, strict=True)) / 2 >= 0.5


class DemandModel:
    """Update once per completed local minute. None marks a coverage gap."""

    def __init__(
        self,
        floors: tuple[Floor, ...],
        settings: Learning,
        *,
        category: Category = "residential",
    ):
        self.category = category
        self.floors = floors
        self.settings = settings
        self.slots: dict[int, Slot] = {}
        self.cutoff: datetime | None = None
        self.recent: deque[tuple[datetime, Counts]] = deque(maxlen=2 * WINDOW)
        self.exposure = self.calls = self.historical = 0
        self.shifts = self.cooldown = 0
        self._decay = 0.5 ** (1 / settings.half_life_minutes)

    def _get_slot(self, at: datetime) -> Slot:
        key = _slot(at)
        if key not in self.slots:
            self.slots[key] = Slot([0.0] * len(self.floors))
        return self.slots[key]

    def seed(self, at: datetime, origin: int) -> None:
        """A historical call provides an origin, never proof of continuous coverage."""
        if self.exposure or (self.cutoff is not None and at < self.cutoff):
            raise ValueError("History must be chronological and precede live learning")
        index = tuple(f.number for f in self.floors).index(origin)
        self._get_slot(at).origins[index] += 1
        self.historical += 1
        self.cutoff = at

    def _check_time(self, at: datetime) -> None:
        if at.second or at.microsecond or at.tzinfo is not None:
            raise ValueError("Use a local minute boundary")
        if self.cutoff is not None and at < self.cutoff:
            raise ValueError("Forecast would include future observations")

    def _validate(self, counts: Counts) -> None:
        if len(counts) != len(self.floors) or any(
            type(n) is not int or n < 0 for n in counts
        ):
            raise ValueError("Expected one nonnegative integer count per floor")

    def predict(self, at: datetime, pending: Counts | None = None) -> Forecast:
        self._check_time(at)
        if pending is None:
            pending = (0,) * len(self.floors)
        self._validate(pending)
        settings = self.settings
        informative = settings.cold_start == "prior"
        evidence = [float(n) for n in pending]
        calls = exposure = 0.0
        for key, slot in self.slots.items():
            w = _weight(key, _slot(at))
            exposure += w * slot.exposure
            calls += w * slot.calls
            for index, n in enumerate(slot.origins):
                evidence[index] += w * n

        mass = sum(evidence)
        # Pure mode abstains before evidence, then uses Jeffreys smoothing.
        prior = (
            _prior(self.floors, at, settings.prior_strength, self.category)
            if informative
            else [0.5 if mass else 0.0] * len(self.floors)
        )
        total = mass + sum(prior)
        estimates = []
        for floor, n, alpha in zip(self.floors, evidence, prior, strict=True):
            p = (n + alpha) / total if total else None
            sd = sqrt(p * (1 - p) / (total + 1)) if p is not None else None
            estimates.append(FloorEstimate(floor.number, p, sd))

        observed_calls = calls
        if informative:
            calls += settings.prior_strength
            exposure += settings.prior_strength * 60 / settings.prior_calls_hour
        rate = calls / exposure if exposure else None
        # Predictive variation includes both Poisson noise and rate uncertainty.
        # A zero shape cannot define a proper Gamma distribution.
        count_sd = sqrt(rate * (1 + 1 / exposure)) if rate else None
        if self.cooldown:
            status = "drift"
        elif not mass:
            status = "prior" if informative else "cold"
        elif (
            observed_calls < MIN_CALLS
            or len(self.recent) < WINDOW
            or not rate
            or at != self.cutoff
        ):
            status = "learning"
        else:
            status = "ready"
        return Forecast(status, status != "ready", rate, count_sd, tuple(estimates))

    def _accumulate(self, at: datetime, counts: Counts) -> None:
        for slot in self.slots.values():
            slot.exposure *= self._decay
            slot.calls *= self._decay
            slot.origins = [n * self._decay for n in slot.origins]
        slot = self._get_slot(at)
        slot.exposure += 1
        slot.calls += sum(counts)
        for i, n in enumerate(counts):
            slot.origins[i] += n

    def update(self, at: datetime, counts: Counts | None) -> None:
        self._check_time(at)
        if counts is not None:
            self._validate(counts)
        if counts is None or at != self.cutoff:
            self.recent.clear()
        self.cutoff = at + MINUTE
        if counts is None:
            return
        self.exposure += 1
        self.calls += sum(counts)
        self.recent.append((at, counts))
        self.cooldown = max(0, self.cooldown - 1)
        if not self.cooldown and _shift(self.recent):
            self.shifts += 1
            self.cooldown = WINDOW
            self.slots.clear()
            self.recent = deque(list(self.recent)[-WINDOW:], maxlen=2 * WINDOW)
            for minute, values in self.recent:
                self._accumulate(minute, values)
        else:
            self._accumulate(at, counts)

    def parameters(self) -> dict:
        return {
            "version": VERSION,
            "cutoff": self.cutoff.isoformat() if self.cutoff else None,
            "slots": {str(key): asdict(slot) for key, slot in self.slots.items()},
            "recent": [
                [minute.isoformat(), list(counts)] for minute, counts in self.recent
            ],
            "exposure": self.exposure,
            "calls": self.calls,
            "historical": self.historical,
            "shifts": self.shifts,
            "cooldown": self.cooldown,
        }

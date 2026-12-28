"""Anonymous virtual instruments and bounded estimation from observations alone."""

from dataclasses import asdict, dataclass
from random import Random

from .config import Sensors
from .domain import Event


@dataclass(frozen=True)
class Reading:
    entered: int | None
    exited: int | None
    depth: int | None
    kg: float | None


@dataclass(frozen=True)
class Estimate:
    counter: int | None
    weight: float | None
    riders: int | None
    confidence: float
    reconciled: bool


class Instruments:
    """Independent streams keep each channel comparable across ablations."""

    def __init__(self, settings: Sensors):
        self.settings = settings
        self.mass = Random(f"{settings.seed}/mass")
        self.counter, self.depth, self.load, self.lobby, self.telemetry = (
            Random(f"{settings.seed}/{name}")
            for name in ("counter", "depth", "load", "lobby", "telemetry")
        )

    def online(self, rng: Random) -> bool:
        return rng.random() >= self.settings.outage

    def _scan(self, rng: Random, people: int) -> int:
        return sum(rng.random() >= self.settings.miss for _ in range(people)) + int(
            rng.random() < self.settings.false_positive
        )

    def queue(self, waiting: int) -> int | None:
        if self.settings.lobby and self.online(self.lobby):
            return self._scan(self.lobby, waiting)
        return None

    def party_mass(self, people: int) -> int:
        return round(
            self.settings.cargo_kg
            + sum(self.mass.triangular(40, 110, 75) for _ in range(people))
        )

    def cabin(
        self, entering: int, leaving: int, people: int, total_kg: int | None
    ) -> Reading:
        s = self.settings
        entered = exited = depth = kg = None
        if s.counter and self.online(self.counter):
            counts = [0, 0]
            for direction, number in enumerate((entering, leaving)):
                for _ in range(number):
                    if self.counter.random() >= s.miss:
                        counts[direction ^ int(self.counter.random() < s.reverse)] += 1
                counts[direction] += int(self.counter.random() < s.false_positive)
            entered, exited = counts
        if s.depth and self.online(self.depth):
            depth = self._scan(self.depth, people)
        if s.load and self.online(self.load):
            # The simulator currently carries one party. Explicit party mass
            # includes its cargo. Otherwise draw a synthetic mass per rider.
            mass = 0.0
            if people:
                mass = total_kg or self.party_mass(people)
            kg = round(max(0, mass + self.load.gauss(0, s.noise_kg)), 2)
        return Reading(entered, exited, depth, kg)


class Fusion:
    """Filter crossing increments with absolute depth and load observations."""

    def __init__(self, capacity: int, settings: Sensors):
        self.capacity = capacity
        self.settings = settings
        self.counter = 0
        self.previous = 0
        self.reliability = 1.0

    def _bound(self, x: float) -> int:
        return max(0, min(round(x), self.capacity))

    def update(self, sample: Reading) -> Estimate:
        s = self.settings
        evidence = []
        counter = weight = None
        if sample.entered is not None and sample.exited is not None:
            delta = sample.entered - sample.exited
            self.counter = counter = self._bound(self.counter + delta)
            quality = (1 - s.miss) * (1 - s.reverse) * (1 - s.false_positive)
            proposal = self.previous + delta
            if not 0 <= proposal <= self.capacity:
                quality *= 0.25
            evidence.append((self._bound(proposal), quality * self.reliability))
        if sample.depth is not None:
            evidence.append(
                (self._bound(sample.depth), (1 - s.miss) * (1 - s.false_positive))
            )
        if sample.kg is not None:
            weight = min(self.capacity, sample.kg / s.average_kg)
            evidence.append((weight, 0.6 / (1 + (s.noise_kg / s.average_kg) ** 2)))
        total = sum(w for _, w in evidence)
        reconciled = (
            sample.depth == 0
            and sample.kg is not None
            and sample.kg < s.average_kg / 4
            and s.noise_kg < s.average_kg / 4
            and s.miss < 0.25
        )
        if reconciled:
            self.previous = 0
            self.reliability = 1.0
            return Estimate(counter, weight, 0, 0.95, True)
        if not total:
            self.reliability = 0
            return Estimate(counter, weight, None, 0, False)
        mean = sum(x * w for x, w in evidence) / total
        disagreement = sum(w * abs(x - mean) for x, w in evidence) / total
        confidence = min(1, total / 2) / (1 + disagreement)
        self.previous = self._bound(mean)
        self.reliability = min(1, total) / (1 + disagreement)
        return Estimate(counter, weight, self.previous, round(confidence, 3), False)


class SensorSuite:
    """Sample current physical events and expose only delivered packets."""

    def __init__(self, settings: Sensors, capacities: dict[str, int]):
        self.settings = settings
        self.instruments = Instruments(settings)
        self.filters = {
            key: Fusion(capacity, settings) for key, capacity in capacities.items()
        }
        self._waiting: dict[int, int] = {}
        self.disconnected: set[str] = set()
        self.queues: dict[int, dict] = {}
        self.cabins: dict[str, dict] = {key: {} for key in capacities}
        self.pending = 0
        self.latest: dict[str, int] = {}
        self.links: dict[str, bool] = {}

    def ready(self, key: str) -> bool:
        return (
            key not in self.disconnected
            and self.links.get(key, False)
            and self.cabins[key].get("telemetry", {}).get("heartbeat", False)
        )

    def position(self, key: str) -> int:
        if not self.ready(key):
            raise ValueError("Missing current position")
        return self.cabins[key]["telemetry"]["floor"]

    def measure(self, key: str, event: Event, load_kg: int | None = None) -> dict:
        kind = event.kind
        car = event.car
        packet = {"sample_ms": event.time_ms}
        if kind in ("arrival", "unserved", "boarded"):
            floor = car.floor if kind == "boarded" else event.origin
            self._waiting[floor] = self._waiting.get(floor, 0) + (
                event.count if kind == "arrival" else -event.count
            )
            observed = self.instruments.queue(self._waiting[floor])
            packet["lobby"] = {
                "floor": floor,
                "waiting": observed,
                "confidence": (1 - self.settings.miss)
                * (1 - self.settings.false_positive)
                if observed is not None
                else 0,
            }
        if kind in ("boarded", "exited"):
            packet["reading"] = asdict(
                self.instruments.cabin(
                    event.count if kind == "boarded" else 0,
                    event.count if kind == "exited" else 0,
                    car.occupancy,
                    load_kg,
                )
            )
        if kind not in ("arrival", "unserved"):
            self.links[key] = False
            self.latest[key] = event.seq
            if key in self.disconnected and "reading" in packet:
                packet["reading"] = asdict(Reading(None, None, None, None))
            online = (
                key not in self.disconnected
                and self.settings.telemetry
                and self.instruments.online(self.instruments.telemetry)
            )
            packet["telemetry"] = {
                "heartbeat": online,
                "floor": car.floor if online else None,
                "door": (
                    "closed"
                    if car.state.value in {"idle", "moving"}
                    else car.state.value
                )
                if online
                else None,
            }
        return packet

    def deliver(self, key: str, seq: int, packet: dict) -> None:
        cabin = self.cabins[key]
        if "lobby" in packet:
            row = packet["lobby"]
            self.queues[row["floor"]] = {**row, "sample_ms": packet["sample_ms"]}
        if "reading" in packet:
            estimate = self.filters[key].update(Reading(**packet["reading"]))
            packet["estimate"] = asdict(estimate)
            cabin.update(
                reading=packet["reading"],
                estimate=packet["estimate"],
                sample_ms=packet["sample_ms"],
            )
        if "telemetry" in packet:
            cabin["telemetry"] = {
                **packet["telemetry"],
                "sample_ms": packet["sample_ms"],
            }
            self.links[key] = seq == self.latest[key]

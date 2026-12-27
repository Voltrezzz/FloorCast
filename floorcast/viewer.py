"""Project a single residential run into a bounded, browser-safe snapshot."""

from collections import deque
from dataclasses import asdict
from math import ceil
from statistics import mean, median

from .domain import CAPACITY, FLOOR_MS, FLOORS, Event
from .simulation import Simulation


class Viewer:
    def __init__(self, now: int):
        self.cursor = 0
        self.last_seen = now
        self.reset(now)

    def reset(self, now: int) -> None:
        self.sim = Simulation()
        self.running = False
        self.speed = 1
        self.updated = now
        self.events: deque[dict] = deque(maxlen=32)
        self.motion: dict[str, int] | None = None
        self.floors = {
            floor: {
                "number": floor,
                "purpose": "Lobby" if floor == 0 else "Residential",
                "waiting": 0,
                "boarded": 0,
                "exited": 0,
            }
            for floor in FLOORS
        }
        self.waits: list[int] = []
        self.served = 0
        self.empty_floors = 0
        self.add(FLOORS[0], FLOORS[-1])

    def add(self, origin: int, destination: int) -> None:
        if len(self.sim.calls) >= 1000:
            raise ValueError("Reset this run before adding more than 1000 trips")
        self.sim.request(str(len(self.sim.calls)), origin, destination)
        self._collect(self.sim.advance(self.sim.now), origin)
        self.cursor += 1

    def _collect(self, events: tuple[Event, ...], origin: int | None = None) -> None:
        for event in events:
            car = event.car
            floor = car.floor
            if event.kind == "arrival":
                if origin is None:
                    raise RuntimeError("Manual arrival requires an origin")
                floor = origin
                self.floors[floor]["waiting"] += 1
            elif event.kind == "boarded":
                self.floors[floor]["waiting"] -= 1
                self.floors[floor]["boarded"] += 1
                self.waits.append(event.wait_ms)
            elif event.kind == "exited":
                self.floors[floor]["exited"] += 1
                self.served += 1
            elif event.kind == "departed":
                distance = abs(car.target - floor)
                self.motion = {
                    "start_ms": event.time_ms,
                    "end_ms": event.time_ms + distance * FLOOR_MS,
                }
            elif event.kind == "landed":
                if not car.occupancy:
                    self.empty_floors += (
                        self.motion["end_ms"] - self.motion["start_ms"]
                    ) // FLOOR_MS
                self.motion = None
            self.events.append(
                {
                    "seq": event.seq,
                    "time_ms": event.time_ms,
                    "kind": event.kind,
                    "floor": floor,
                    "target": car.target,
                }
            )

    def advance(self, now: int) -> None:
        elapsed = now - self.updated
        self.updated = now
        if not self.running or elapsed <= 0:
            return
        self._collect(self.sim.advance_until_idle(self.sim.now + elapsed * self.speed))
        if not self.sim.pending:
            self.running = False
        self.cursor += 1

    def snapshot(self) -> dict:
        waits = sorted(self.waits)
        return {
            "cursor": self.cursor,
            "running": self.running,
            "speed": self.speed,
            "time_ms": self.sim.now,
            "car": asdict(self.sim.car),
            "capacity": CAPACITY,
            "motion": self.motion,
            "floors": list(self.floors.values()),
            "events": list(self.events),
            "waiting": sum(f["waiting"] for f in self.floors.values()),
            "served": self.served,
            "empty_floors": self.empty_floors,
            "mean_ms": mean(waits) if waits else None,
            "median_ms": median(waits) if waits else None,
            "p95_ms": waits[ceil(0.95 * len(waits)) - 1] if waits else None,
        }

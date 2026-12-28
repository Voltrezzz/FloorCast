"""Project a single residential run into a bounded, browser-safe snapshot."""

from collections import deque
from dataclasses import asdict
from math import ceil
from statistics import mean, median

from .config import Group, Role, Scenario
from .demand import MAX_REQUESTS, generate
from .domain import Event, Request
from .forecast import HistoryRows, LiveForecast
from .maintenance import MaintenanceCommand
from .simulation import Simulation


class Viewer:
    def __init__(self, now: int):
        self.cursor = 0
        self.run_id: int | None = None
        self.saved_ms = 0
        self.saved_cursor = 0
        self.last_seen = now
        self.revision = 1
        self.scenario = Scenario()
        self._arrivals: tuple[Request, ...] = ()
        self._history: HistoryRows = ()
        self.reset(now)

    def configure(
        self, now: int, scenario: Scenario, history: HistoryRows = ()
    ) -> None:
        arrivals = generate(scenario)
        self.scenario = scenario
        self._arrivals = arrivals
        self._history = history
        self.revision += 1
        self.reset(now)

    def reset(self, now: int) -> None:
        building = self.scenario.building
        self.sim = Simulation(
            building=building,
            parking=self.scenario.parking,
            sensors=self.scenario.sensors,
            horizon_ms=self.horizon,
            forecast_factory=lambda: LiveForecast(
                building.floors,
                self.scenario.learning,
                self.scenario.demand.start(),
                self._history,
                category=building.category,
            ),
        )
        self.running = False
        self.speed = 1
        self.updated = now
        self.events: deque[dict] = deque(maxlen=32)
        self.uncommitted: list[tuple[Event, dict]] = []
        self.inputs: list[Request] = []
        self.controls: list[tuple[int, int, MaintenanceCommand]] = []
        self.control_count = 0
        self.operational_events: deque[dict] = deque(maxlen=16)
        self._observed_refs: dict[str, str] = {}
        self.profiles = {
            f"E{i}": profile for i, profile in enumerate(building.fleet, 1)
        }
        self.motions: dict[str, dict[str, int]] = {}
        self.unserved = 0
        self.floors = {
            floor.number: {
                **floor.model_dump(),
                "waiting": 0,
                "boarded": 0,
                "exited": 0,
            }
            for floor in building.floors
        }
        self.waits: list[int] = []
        self.served = 0
        self.empty_floors = 0
        self.parking_floors = 0
        self.parking_moves = 0
        self.manual_count = 0
        for arrival in self._arrivals:
            self.sim.request(
                arrival.request_id,
                arrival.origin,
                arrival.destination,
                count=arrival.count,
                at_ms=arrival.time_ms,
                source=arrival.source,
                role=arrival.role,
                group=arrival.group,
                urgent=arrival.urgent,
            )
        if self.scenario.demand.mode == "manual":
            levels = building.floor_numbers
            self.add(0, levels[-1] or levels[0])
            self.inputs.clear()  # The fixture trip is reproduced by reset.
        else:
            # Settle any zero-delay decision before the first checkpoint.
            self._collect(self.sim.advance(0))
        self.cursor += 1

    @property
    def forecast(self) -> LiveForecast:
        assert self.sim.forecast is not None
        return self.sim.forecast

    @property
    def horizon(self) -> int:
        demand = self.scenario.demand
        return 0 if demand.mode == "manual" else demand.horizon_ms

    @property
    def can_play(self) -> bool:
        return bool(
            self.sim.pending
            or self.sim.parking_pending
            or self.sim.sensor_pending
            or self.sim.maintenance_pending
            or self.sim.now < self.horizon
        )

    def add(
        self,
        origin: int,
        destination: int,
        count: int = 1,
        *,
        role: Role = "passenger",
        group: Group | None = None,
        urgent: bool = False,
        load_kg: int | None = None,
    ) -> None:
        if self.scenario.demand.mode == "automatic":
            raise ValueError("Select manual or hybrid mode to add trips")
        if self.manual_count + len(self._arrivals) >= MAX_REQUESTS:
            raise ValueError("Reset this run before adding more than 1000 trips")
        request_id = f"manual-{self.manual_count}"
        self.sim.request(
            request_id,
            origin,
            destination,
            count=count,
            role=role,
            group=group,
            urgent=urgent,
            load_kg=load_kg,
        )
        self.inputs.append(
            Request(
                request_id,
                origin,
                destination,
                count,
                self.sim.now,
                role=role,
                group=group,
                urgent=urgent,
                load_kg=load_kg,
            )
        )
        self.manual_count += 1
        self._collect(self.sim.advance(self.sim.now))
        self.cursor += 1

    def maintain(self, command: MaintenanceCommand) -> None:
        if self.control_count >= 1000:
            raise ValueError("Reset the run before adding more maintenance controls")
        self.sim.maintain(command)
        self.controls.append((self.sim.now, self.manual_count, command))
        self.control_count += 1
        self._collect(self.sim.advance(self.sim.now))
        self.cursor += 1

    def _collect(self, events: tuple[Event, ...]) -> None:
        for event in events:
            car = event.car
            key = event.car_id or "E1"
            profile = self.profiles[key]
            floor = car.floor
            if event.kind == "arrival":
                floor = event.origin
                self.floors[floor]["waiting"] += event.count
                self._observed_refs[event.request_id] = (
                    f"call-{len(self._observed_refs)}"
                )
            elif event.kind == "unserved":
                floor = event.origin
                self.floors[floor]["waiting"] -= event.count
                self.unserved += 1
            elif event.kind == "boarded":
                self.floors[floor]["waiting"] -= event.count
                self.floors[floor]["boarded"] += event.count
                self.waits.extend([event.wait_ms] * event.count)
            elif event.kind == "exited":
                self.floors[floor]["exited"] += event.count
                self.served += event.count
            elif event.kind == "parking_started":
                self.parking_moves += 1
            elif event.kind in {"departed", "parking_departed"}:
                distance = abs(car.target - floor)
                self.motions[key] = {
                    "start_ms": event.time_ms,
                    "end_ms": event.time_ms + distance * profile.floor_ms,
                }
            elif event.kind in {"landed", "parking_landed"}:
                motion = self.motions.pop(key)
                if not car.occupancy:
                    distance = (
                        motion["end_ms"] - motion["start_ms"]
                    ) // profile.floor_ms
                    self.empty_floors += distance
                    if event.kind == "parking_landed":
                        self.parking_floors += distance
            observed = {
                "seq": event.seq,
                "time_ms": event.time_ms,
                "kind": event.kind,
                "floor": floor,
                "target": car.target,
                "count": event.count
                if event.kind not in {"arrival", "unserved"}
                else 0,
            }
            if (
                self.sim.fleet_dispatch
                or self.scenario.parking.policy != "last"
                or self.sim.sensors
                or event.source == "maintenance"
                or event.kind == "pickup_released"
            ):
                observed.update(car_id=event.car_id, reason=event.reason)
                if event.car_id is None:
                    observed["target"] = None
            if event.source == "sensor":
                observed["target"] = None
                observed["floor"] = event.origin
            else:
                self.events.append(observed)
            if event.source == "maintenance" or event.kind == "pickup_released":
                self.operational_events.append(observed)
            self.uncommitted.append(
                (
                    event,
                    {
                        **observed,
                        "request_ref": self._observed_refs[event.request_id]
                        if event.request_id is not None
                        else None,
                        "direction": ("up" if event.destination > floor else "down")
                        if event.kind == "arrival"
                        else None,
                        "wait_ms": event.wait_ms,
                        "ride_ms": event.ride_ms,
                    },
                )
            )

    def advance_to(self, target: int) -> None:
        if self.sim.now < self.horizon:
            self._collect(self.sim.advance(min(target, self.horizon)))
        if self.sim.now < target:
            self._collect(self.sim.advance_until_idle(target))

    def advance(self, now: int) -> None:
        elapsed = now - self.updated
        self.updated = now
        if not self.running or elapsed <= 0:
            return
        self.advance_to(self.sim.now + elapsed * self.speed)
        if not self.can_play:
            self.running = False
        self.cursor += 1

    def snapshot(self) -> dict:
        waits = sorted(self.waits)
        return {
            "cursor": self.cursor,
            "sensors": {
                "cabins": {
                    key: {
                        **row,
                        "rated_kg": self.profiles[key].rated_kg,
                        "current": self.sim.sensors.ready(key),
                    }
                    for key, row in self.sim.sensors.cabins.items()
                },
                "queues": self.sim.sensors.queues.copy(),
            }
            if self.sim.sensors
            else None,
            "forecast": self.forecast.snapshot(),
            "maintenance": {
                "feed_online": self.sim.feed_online,
                "censored_minutes": self.forecast.censored_minutes,
                "events": list(self.operational_events),
            },
            "running": self.running,
            "speed": self.speed,
            "time_ms": self.sim.now,
            "car": asdict(self.sim.car),
            "capacity": self.profiles["E1"].capacity,
            "cars": [
                {
                    "id": key,
                    "car": asdict(car),
                    "group": self.profiles[key].group,
                    "capacity": self.profiles[key].capacity,
                    "motion": self.motions.get(key),
                    "parking": self.sim.parking_status(key),
                    "maintenance": self.sim.maintenance_status(key),
                }
                for key, car in self.sim.cars.items()
            ],
            "unserved": self.unserved,
            "can_play": self.can_play,
            "revision": self.revision,
            "scenario": self.scenario.model_dump(mode="json"),
            "motion": self.motions.get("E1"),
            "floors": [floor.copy() for floor in self.floors.values()],
            "events": list(self.events),
            "waiting": sum(f["waiting"] for f in self.floors.values()),
            "served": self.served,
            "empty_floors": self.empty_floors,
            "parking_floors": self.parking_floors,
            "parking_moves": self.parking_moves,
            "mean_ms": mean(waits) if waits else None,
            "median_ms": median(waits) if waits else None,
            "p95_ms": waits[ceil(0.95 * len(waits)) - 1] if waits else None,
        }

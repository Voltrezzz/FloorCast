"""Headless, single-writer simulation with non-preemptive service per car."""

import json
import re
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Literal, get_args

from .clock import Clock, Stage, milliseconds
from .config import Building, Elevator, Group, Parking, Role, Sensors
from .dispatch import AGING_MS, IdleCar, Ticket, degraded_dispatch, dispatch
from .domain import Car, Event, HallCall, Request, State
from .forecast import MINUTE_MS, LiveForecast
from .learning import Forecast
from .maintenance import (
    Coverage,
    Diagnostic,
    Maintenance,
    MaintenanceCommand,
    Restore,
    Withdraw,
    anomaly,
)
from .parking import (
    REVIEW_MS,
    Decision,
    MedianParking,
    Position,
    Standby,
    choose,
    choose_horizon,
    delay_ms,
)
from .sensors import SensorSuite


class FCFS:
    """Only currently observable calls enter this queue."""

    def __init__(self):
        self._waiting: deque[HallCall] = deque()

    def observe(self, call: HallCall) -> None:
        self._waiting.append(call)

    def assign(self, eligible: bool) -> HallCall | None:
        return self._waiting.popleft() if eligible and self._waiting else None


@dataclass
class _Unit:
    id: str
    profile: Elevator
    car: Car
    maintenance: Maintenance
    active: Request | None = None
    active_call: HallCall | None = None
    pickup_released: bool = False
    boarded_at: int | None = None
    riders: list[tuple[Request, int]] = field(default_factory=list)
    heading: int = 1
    trips: int = 0
    standby: Standby = field(default_factory=Standby)

    @property
    def accepting(self) -> bool:
        return self.car.available and self.maintenance.status in {
            "in_service",
            "scheduled",
        }

    @property
    def idle(self) -> bool:
        return (
            self.active is None
            and self.accepting
            and self.car.state is State.IDLE
            and not self.car.occupancy
        )

    @property
    def trip(self) -> Request:
        if self.active is None:
            raise RuntimeError("No active trip")
        return self.active


class Simulation:
    def __init__(
        self,
        *,
        available: bool = True,
        building: Building | None = None,
        policy: Callable[[], FCFS] = FCFS,
        parking: Parking | MedianParking | None = None,
        sensors: Sensors | None = None,
        horizon_ms: int = 0,
        forecast_factory: Callable[[], LiveForecast] | None = None,
        horizon_observer: Callable[[int, Decision], None] | None = None,
    ):
        if type(available) is not bool:
            raise ValueError("Availability must be boolean")
        self._available = available
        self.building = Building() if building is None else building
        if self.fleet_dispatch and policy is not FCFS:
            raise ValueError("Select a fleet policy on the building")
        self._policy_factory = policy
        self.sensor_settings = sensors
        self.parking = parking or Parking()
        self.horizon_ms = milliseconds(horizon_ms)
        self._forecast_factory = forecast_factory
        self._horizon_observer = horizon_observer
        self.reset()

    @property
    def collective(self) -> bool:
        return self.building.engine == "collective"

    @property
    def fleet_dispatch(self) -> bool:
        return bool(self.building.cars) or self.collective

    def reset(self) -> None:
        """Start a fresh run. Submit the same inputs again for replay."""
        self._clock = Clock()
        self._units = {
            f"E{i}": _Unit(
                f"E{i}",
                profile,
                Car(
                    available=self._available and profile.available, floor=profile.start
                ),
                Maintenance(
                    "in_service" if self._available and profile.available else "offline"
                ),
            )
            for i, profile in enumerate(self.building.fleet, 1)
        }
        self._waiting: dict[str, Ticket] = {}
        self._unfinished: dict[str, int] = {}
        self._scheduled = False
        self._eligibility_changed = False
        self.feed_online = True
        self._feed_since = 0
        self._policy = self._policy_factory()
        self._calls: list[HallCall] = []
        self._events: list[Event] = []
        self._next_seq = 0
        self._ids: set[str] = set()
        self._requests: dict[str, Request] = {}
        self._pending = 0
        self.forecast = self._forecast_factory() if self._forecast_factory else None
        self.sensors = None
        if self.sensor_settings and self.sensor_settings.enabled:
            self.sensors = SensorSuite(
                self.sensor_settings,
                {k: u.profile.capacity for k, u in self._units.items()},
            )
        for unit in self._units.values():
            if self.sensors:
                self._sample(Event(-1, 0, "initial", None, unit.car, car_id=unit.id))
            self._observe(unit)

    @property
    def car(self) -> Car:
        return self._units["E1"].car

    @property
    def cars(self) -> dict[str, Car]:
        return {key: u.car for key, u in self._units.items()}

    @property
    def now(self) -> int:
        return self._clock.now

    @property
    def pending(self) -> int:
        """Accepted requests, including future arrivals, through final closure."""
        return self._pending or int(
            self.collective and any(u.active for u in self._units.values())
        )

    @property
    def calls(self) -> tuple[HallCall, ...]:
        return tuple(self._calls)

    def pause(self) -> None:
        self._clock.paused = True

    def resume(self) -> None:
        self._clock.paused = False

    def play(self, elapsed_ms: int, speed: int = 1) -> tuple[Event, ...]:
        if type(speed) is not int or speed <= 0:
            raise ValueError("Playback speed must be a positive integer")
        return self.advance(self.now + milliseconds(elapsed_ms) * speed)

    def advance(self, until_ms: int) -> tuple[Event, ...]:
        self._clock.advance(until_ms)
        if self.forecast:
            self.forecast.advance(min(self.now, self.horizon_ms))
        batch = tuple(self._events)
        self._events.clear()
        return batch

    def advance_until_idle(self, until_ms: int) -> tuple[Event, ...]:
        """Drain passenger trips and any finite parking work, respecting the horizon."""
        if self._clock.paused or until_ms < self.now:
            return self.advance(until_ms)
        milliseconds(until_ms)
        events = []
        # Immediate controls can be the only work queued on an idle fleet.
        while self._clock.next_deadline == self.now or (
            self.now < until_ms
            and (
                self.pending
                or self.parking_pending
                or self.maintenance_pending
                or self.sensor_pending
            )
        ):
            events.extend(self.advance(min(until_ms, self._clock.next_deadline)))
        return tuple(events)

    def request(
        self,
        request_id: str,
        origin: int,
        destination: int,
        *,
        count: int = 1,
        at_ms: int | None = None,
        source: Literal["manual", "synthetic"] = "manual",
        role: Role = "passenger",
        group: Group | None = None,
        urgent: bool = False,
        load_kg: int | None = None,
    ) -> None:
        at = self.now if at_ms is None else milliseconds(at_ms)
        if at < self.now or not self._available:
            raise ValueError("Past arrival or unavailable car")
        if (
            not isinstance(request_id, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", request_id)
            or request_id in self._ids
        ):
            raise ValueError("Expected a unique request ID")
        if (
            any(
                type(f) is not int or f not in self.building.floor_numbers
                for f in (origin, destination)
            )
            or origin == destination
        ):
            raise ValueError("Expected distinct building floors")
        if type(count) is not int or not 1 <= count <= self.building.max_capacity:
            raise ValueError("Party must fit in the car")
        if self.collective and type(load_kg) is int and load_kg < count:
            raise ValueError(
                "Party load must allow at least one kilogram per passenger"
            )
        if (
            role not in get_args(Role)
            or (group is not None and group not in get_args(Group))
            or type(urgent) is not bool
            or (
                load_kg is not None
                and (type(load_kg) is not int or not 1 <= load_kg <= 10000)
            )
        ):
            raise ValueError("Invalid service requirements")
        if not self.fleet_dispatch and (
            role != "passenger" or group is not None or urgent or load_kg is not None
        ):
            raise ValueError("Configure a fleet for special service")
        request = Request(
            request_id,
            origin,
            destination,
            count,
            at,
            source,
            role,
            group,
            urgent,
            load_kg,
        )
        self._ids.add(request_id)
        self._pending += 1
        self._clock.schedule(at - self.now, Stage.CALL, lambda: self._arrive(request))

    def _emit(
        self,
        kind: str,
        request: Request,
        *,
        unit: _Unit | None = None,
        reason: str | None = None,
        wait_ms: int | None = None,
        ride_ms: int | None = None,
    ) -> None:
        self._events.append(
            Event(
                self._next_seq,
                self.now,
                kind,
                request.request_id,
                unit.car if unit else self.car,
                wait_ms,
                ride_ms,
                request.origin if kind in {"arrival", "unserved"} else None,
                request.count
                if kind in {"arrival", "boarded", "exited", "unserved"}
                else 0,
                request.destination if kind == "arrival" else None,
                request.source,
                unit.id
                if unit and (self.fleet_dispatch or self.parking.policy != "last")
                else None,
                reason,
            )
        )
        self._next_seq += 1

        if self.sensors and kind in {
            "arrival",
            "unserved",
            "boarded",
            "exited",
            "opening",
            "open",
            "closing",
            "closed",
            "landed",
            "idle",
            "departed",
        }:
            load = request.load_kg
            if self.collective and unit and kind in {"boarded", "exited"}:
                load = sum(r.load_kg for r, _ in unit.riders)
            self._sample(self._events[-1], load)

    @property
    def sensor_pending(self) -> bool:
        return bool(self.sensors and self.sensors.pending)

    def _sample(self, event: Event, load: int | None = None) -> None:
        suite = self.sensors
        if not suite:
            return
        key = event.car_id or "E1"
        packet = suite.measure(key, event, load)
        suite.pending += 1

        def deliver():
            suite.pending -= 1
            suite.deliver(key, event.seq, packet)
            self._events.append(
                Event(
                    self._next_seq,
                    self.now,
                    "sensor_sample",
                    None,
                    event.car,
                    car_id=key if "telemetry" in packet else None,
                    origin=packet.get("lobby", packet.get("telemetry", {})).get(
                        "floor"
                    ),
                    source="sensor",
                    reason=json.dumps(packet, sort_keys=True),
                )
            )
            self._next_seq += 1

        if suite.settings.delay_ms:
            self._clock.schedule(suite.settings.delay_ms, Stage.PHYSICAL, deliver)
        else:
            deliver()

    def _arrive(self, request: Request) -> None:
        if self.sensors and request.load_kg is None:
            request = replace(
                request, load_kg=self.sensors.instruments.party_mass(request.count)
            )
        if self.collective:
            self._unfinished[request.request_id] = request.count
        self._emit("arrival", request)
        seq = len(self._calls)
        # Opaque IDs prevent caller-provided labels from revealing destinations.
        call = HallCall(
            seq,
            self.now,
            f"call-{seq}",
            request.origin,
            "up" if request.destination > request.origin else "down",
        )
        self._calls.append(call)
        if self.forecast:
            self.forecast.call(min(call.time_ms, self.horizon_ms), call.origin)
        if self.fleet_dispatch:
            allowed = frozenset(
                u.id for u in self._units.values() if self._compatible(u, request)
            )
            if not allowed:
                self._clock.schedule(0, Stage.SERVICE, lambda: self._reject(request))
                return
            self._waiting[call.request_id] = Ticket(call, allowed, request.urgent)
        else:
            if not self._units["E1"].accepting:
                self._clock.schedule(0, Stage.SERVICE, lambda: self._reject(request))
                return
            self._policy.observe(call)
        self._requests[call.request_id] = request
        self._schedule_dispatch()

    def _reject(self, request: Request) -> None:
        self._emit("unserved", request, reason="No eligible elevator")
        self._finish_riders(request)

    def _finish_riders(self, request: Request) -> None:
        if self.collective:
            remaining = self._unfinished[request.request_id] - request.count
            if remaining:
                self._unfinished[request.request_id] = remaining
                return
            del self._unfinished[request.request_id]
        self._pending -= 1

    def _compatible(self, unit: _Unit, request: Request) -> bool:
        """Safety boundary. Neither private landing nor party size reaches ranking."""
        stops = (request.origin, request.destination)
        profile = unit.profile
        # Synthetic mass assumption for parties without a specified total.
        load = request.load_kg or 75 * request.count
        return (
            unit.accepting
            and (
                (load + request.count - 1) // request.count <= profile.rated_kg
                if self.collective
                else request.count <= profile.capacity and load <= profile.rated_kg
            )
            and request.role in profile.roles
            and (request.group is None or request.group == profile.group)
            and (profile.floors is None or all(f in profile.floors for f in stops))
            and (
                request.role == "staff"
                or not any(
                    f.staff_only and f.number in stops for f in self.building.floors
                )
            )
        )

    def _schedule_dispatch(self) -> None:
        if not self._scheduled:
            self._scheduled = True
            self._clock.schedule(0, Stage.DISPATCH, self._dispatch)

    def _dispatch(self) -> None:
        self._scheduled = False
        if not self.fleet_dispatch:
            unit = self._units["E1"]
            if not unit.accepting:
                while call := self._policy.assign(True):
                    self._reject(self._requests.pop(call.request_id))
                return
            call = self._policy.assign(unit.idle)
            if call:
                self._assign(unit, call, None)
            return
        if self._eligibility_changed:
            self._eligibility_changed = False
            for key, ticket in tuple(self._waiting.items()):
                request = self._requests[key]
                allowed = frozenset(
                    u.id for u in self._units.values() if self._compatible(u, request)
                )
                if allowed:
                    self._waiting[key] = replace(ticket, eligible=allowed)
                else:
                    self._waiting.pop(key)
                    self._reject(self._requests.pop(key))
        free = [u for u in self._units.values() if u.idle]
        if self.sensors and any(not self.sensors.ready(u.id) for u in free):
            for key, call in degraded_dispatch(
                self.now, tuple(self._waiting.values()), tuple(u.id for u in free)
            ):
                self._assign(
                    self._units[key],
                    call,
                    "Telemetry unavailable · eligible service by priority and car ID",
                )
            return
        idle = tuple(
            IdleCar(
                u.id,
                self.sensors.position(u.id) if self.sensors else u.car.floor,
                u.profile.floor_ms,
                u.heading,
                u.trips,
            )
            for u in free
        )
        if not idle or not self._waiting:
            return
        queues = {}
        if self.sensors and self.building.policy == "group":
            for ticket in self._waiting.values():
                floor = ticket.call.origin
                row = self.sensors.queues.get(floor)
                if (
                    not row
                    or row["sample_ms"] < ticket.call.time_ms
                    or row["confidence"] < 0.5
                ):
                    queues.clear()
                    break
                queues[floor] = row["waiting"]
        for choice in dispatch(
            self.building.policy,
            self.now,
            tuple(self._waiting.values()),
            idle,
            queues or None,
        ):
            self._assign(self._units[choice.car.id], choice.ticket.call, choice.reason)

    def _assign(self, unit: _Unit, call: HallCall, reason: str | None) -> None:
        request = self._requests.get(call.request_id)
        if (
            request is None
            or not unit.idle
            or not self._compatible(unit, request)
            or self._calls[call.seq] != call
        ):
            raise RuntimeError("Stale or ineligible assignment")
        idle = unit.standby
        if idle.deadline_ms is not None or idle.target is not None:
            self._parking_event(
                unit, "parking_cancelled", "Passenger service takes priority"
            )
        idle.clear()
        self._waiting.pop(call.request_id, None)
        unit.active = self._requests.pop(call.request_id)
        unit.active_call = call
        self._emit("assigned", request, unit=unit, reason=reason)
        self._serve(unit, request.origin)

    def _after(self, delay: int, unit: _Unit, action: Callable[[_Unit], None]) -> None:
        self._clock.schedule(delay, Stage.PHYSICAL, lambda: action(unit))

    def _serve(self, unit: _Unit, target: int) -> None:
        distance = abs(target - unit.car.floor)
        if distance:
            if self.collective and unit.boarded_at is not None:
                # Commit only as far as the next accessible landing. Requests
                # arriving in flight can change the route after that landing.
                stops = unit.profile.floors or self.building.floor_numbers
                current = unit.car.floor
                if target > current:
                    target = min(f for f in stops if current < f <= target)
                else:
                    target = max(f for f in stops if target <= f < current)
                distance = abs(target - unit.car.floor)
            unit.heading = 1 if target > unit.car.floor else -1
            unit.car = unit.car.transition(
                State.MOVING, target, floors=self.building.floor_numbers
            )
            self._emit("departed", unit.trip, unit=unit)
            self._after(distance * unit.profile.floor_ms, unit, self._land)
        else:
            self._open(unit)

    def _land(self, unit: _Unit) -> None:
        unit.car = unit.car.transition(State.CLOSED)
        self._emit("landed", unit.trip, unit=unit)
        if unit.pickup_released:
            self._clock.schedule(0, Stage.SERVICE, lambda: self._continue_trip(unit))
        elif self.collective and unit.boarded_at is not None:
            self._clock.schedule(0, Stage.SERVICE, lambda: self._shared_landing(unit))
        else:
            self._open(unit)

    def _shared_landing(self, unit: _Unit) -> None:
        if self._shared_stop(unit):
            self._open(unit)
        else:
            self._shared_continue(unit)

    def _open(self, unit: _Unit) -> None:
        unit.car = unit.car.transition(State.OPENING)
        self._emit("opening", unit.trip, unit=unit)
        self._after(self.building.open_ms, unit, self._opened)

    def _opened(self, unit: _Unit) -> None:
        unit.car = unit.car.transition(State.OPEN)
        self._emit("open", unit.trip, unit=unit)
        self._clock.schedule(0, Stage.SERVICE, lambda: self._transfer(unit))

    def _transfer(self, unit: _Unit) -> None:
        trip = unit.trip
        if unit.pickup_released:
            self._after(self.building.dwell_ms, unit, self._close)
            return
        if self.collective:
            self._shared_transfer(unit)
            self._after(self.building.dwell_ms, unit, self._close)
            return
        if unit.boarded_at is None:
            if unit.car.floor != trip.origin or not self._compatible(unit, trip):
                raise RuntimeError("Invalid pickup")
            unit.car = unit.car.transfer(trip.count, capacity=unit.profile.capacity)
            unit.boarded_at = self.now
            self._emit("boarded", trip, unit=unit, wait_ms=self.now - trip.time_ms)
            if self.forecast and not self.sensors:
                self.forecast.boarded(self._events[-1].count)
        else:
            if unit.car.floor != trip.destination:
                raise RuntimeError("Invalid exit")
            unit.car = unit.car.transfer(-trip.count, capacity=unit.profile.capacity)
            self._emit("exited", trip, unit=unit, ride_ms=self.now - unit.boarded_at)
        self._after(self.building.dwell_ms, unit, self._close)

    def _close(self, unit: _Unit) -> None:
        unit.car = unit.car.transition(State.CLOSING)
        self._emit("closing", unit.trip, unit=unit)
        self._after(self.building.close_ms, unit, self._closed)

    def _closed(self, unit: _Unit) -> None:
        unit.car = unit.car.transition(State.CLOSED)
        self._emit("closed", unit.trip, unit=unit)
        self._clock.schedule(0, Stage.SERVICE, lambda: self._continue_trip(unit))

    def _continue_trip(self, unit: _Unit) -> None:
        if self.collective:
            self._shared_continue(unit)
            return
        if unit.car.occupancy:
            self._serve(unit, unit.trip.destination)
            return
        unit.car = unit.car.transition(State.IDLE)
        self._emit("idle", unit.trip, unit=unit)
        unit.active = None
        unit.active_call = None
        unit.boarded_at = None
        if unit.pickup_released:
            unit.pickup_released = False
        else:
            unit.trips += 1
            self._pending -= 1
        if unit.maintenance.status == "draining":
            self._offline(unit)
        # Batch all simultaneous releases before choosing the next owners.
        if self.fleet_dispatch:
            self._schedule_dispatch()
        else:
            self._dispatch()

        if self.parking.policy != "last":
            self._clock.schedule(0, Stage.PARK, lambda: self._observe(unit))

    def _shared_candidates(self, unit: _Unit) -> list[Ticket]:
        if not unit.accepting:
            return []
        direction = "up" if unit.heading > 0 else "down"
        tickets = self._waiting.values()
        # Give dispatch a chance to reserve an aged pickup before taking
        # opportunistic work on this sweep.
        if any(
            unit.id in t.eligible
            and self.now - t.call.time_ms >= AGING_MS
            and (t.call.origin != unit.car.floor or t.call.direction != direction)
            for t in tickets
        ):
            return []
        return sorted(
            (
                t
                for t in tickets
                if t.call.origin == unit.car.floor
                and t.call.direction == direction
                and unit.id in t.eligible
            ),
            key=lambda t: (
                not (t.urgent or self.now - t.call.time_ms >= AGING_MS),
                t.call.seq,
            ),
        )

    def _boarding_size(self, unit: _Unit, request: Request) -> int:
        mass = request.load_kg or 75 * request.count
        remaining = unit.profile.rated_kg - sum(
            r.load_kg or 75 * r.count for r, _ in unit.riders
        )
        return min(
            request.count,
            unit.profile.capacity - unit.car.occupancy,
            remaining * request.count // mass,
        )

    def _shared_stop(self, unit: _Unit) -> bool:
        return any(r.destination == unit.car.floor for r, _ in unit.riders) or any(
            self._boarding_size(unit, self._requests[t.call.request_id]) > 0
            for t in self._shared_candidates(unit)
        )

    def _shared_board(self, unit: _Unit, request: Request, call: HallCall) -> None:
        size = self._boarding_size(unit, request)
        if size <= 0:
            return
        mass = request.load_kg or 75 * request.count
        portion_mass = (mass * size + request.count - 1) // request.count
        portion = replace(request, count=size, load_kg=portion_mass)
        if size < request.count:
            self._requests[call.request_id] = replace(
                request, count=request.count - size, load_kg=mass - portion_mass
            )
            eligible = frozenset(
                car.id
                for car in self._units.values()
                if self._compatible(car, self._requests[call.request_id])
            )
            self._waiting[call.request_id] = Ticket(call, eligible, request.urgent)
        unit.car = unit.car.transfer(size, capacity=unit.profile.capacity)
        unit.riders.append((portion, self.now))
        self._emit("boarded", portion, unit=unit, wait_ms=self.now - request.time_ms)
        if self.forecast and not self.sensors:
            self.forecast.boarded(size)

    def _shared_transfer(self, unit: _Unit) -> None:
        for rider, at in tuple(unit.riders):
            if rider.destination == unit.car.floor:
                unit.riders.remove((rider, at))
                unit.car = unit.car.transfer(
                    -rider.count, capacity=unit.profile.capacity
                )
                self._emit("exited", rider, unit=unit, ride_ms=self.now - at)
                self._finish_riders(rider)
        if unit.boarded_at is None:
            call = unit.active_call
            assert call is not None
            unit.heading = 1 if call.direction == "up" else -1
            self._shared_board(unit, unit.trip, call)
            unit.boarded_at = self.now
        for ticket in self._shared_candidates(unit):
            key = ticket.call.request_id
            request = self._requests[key]
            if self._boarding_size(unit, request) > 0:
                self._waiting.pop(key)
                self._requests.pop(key)
                self._emit(
                    "assigned", request, unit=unit, reason="On the current sweep"
                )
                self._shared_board(unit, request, ticket.call)
        self._schedule_dispatch()

    def _shared_continue(self, unit: _Unit) -> None:
        if unit.riders:
            target = min(
                (r.destination for r, _ in unit.riders),
                key=lambda floor: abs(floor - unit.car.floor),
            )
            self._serve(unit, target)
            return
        if (
            self.building.sweep_to_terminal
            and unit.accepting
            and unit.boarded_at is not None
            and any(unit.id in t.eligible for t in self._waiting.values())
            and not any(
                unit.id in t.eligible and self.now - t.call.time_ms >= AGING_MS
                for t in self._waiting.values()
            )
        ):
            stops = unit.profile.floors or self.building.floor_numbers
            terminal = max(stops) if unit.heading > 0 else min(stops)
            if terminal != unit.car.floor:
                self._serve(unit, terminal)
                return
            unit.heading *= -1
        unit.car = unit.car.transition(State.IDLE)
        self._emit("idle", unit.trip, unit=unit)
        unit.active = None
        unit.active_call = None
        unit.boarded_at = None
        if not unit.pickup_released:
            unit.trips += 1
        unit.pickup_released = False
        if unit.maintenance.status == "draining":
            self._offline(unit)
        self._schedule_dispatch()
        if self.parking.policy != "last":
            self._clock.schedule(0, Stage.PARK, lambda: self._observe(unit))

    @property
    def parking_pending(self) -> bool:
        return any(
            u.standby.deadline_ms is not None or u.standby.target is not None
            for u in self._units.values()
        )

    def parking_status(self, key: str) -> dict:
        return self._units[key].standby.status()

    def _parking_event(self, unit: _Unit, kind: str, reason: str | None = None) -> None:
        self._events.append(
            Event(
                self._next_seq,
                self.now,
                kind,
                None,
                unit.car,
                car_id=unit.id,
                source="parking",
                reason=reason,
            )
        )
        self._next_seq += 1

        if kind in {"parking_landed", "parking_departed"}:
            self._sample(self._events[-1])

    def _position(self, unit: _Unit) -> Position:
        profile = unit.profile
        stops = tuple(
            f.number
            for f in self.building.floors
            if (profile.floors is None or f.number in profile.floors)
            and (not f.staff_only or profile.roles == ("staff",))
        )
        target = unit.standby.target
        if target is None:
            target = self.sensors.position(unit.id) if self.sensors else unit.car.floor
        return Position(
            unit.id,
            target,
            profile.floor_ms,
            stops,
            profile.group,
        )

    def _prediction(self) -> Forecast | None:
        if self.forecast is None:
            return None
        self.forecast.advance(min(self.now, self.horizon_ms))
        return self.forecast.predict()

    def _observe(self, unit: _Unit) -> None:
        if (
            self.parking.policy == "last"
            or not unit.idle
            or (self.horizon_ms and self.now >= self.horizon_ms)
        ):
            return
        if self.parking.policy == "median":
            unit.standby.since_ms = self.now
            self._arm(unit, 0)
            return
        if self.sensors and not self.sensors.ready(unit.id):
            unit.standby.since_ms = self.now
            self._arm(unit, self.parking.idle_seconds * 1000)
            return
        # Estimate recent intervals using only calls which have already arrived.
        recent = (
            [c for c in self._calls[-11:] if c.time_ms >= self._feed_since]
            if self.feed_online
            else []
        )
        gap = (
            (recent[-1].time_ms - recent[0].time_ms) / (len(recent) - 1)
            if len(recent) > 1
            else None
        )
        delay = delay_ms(
            self.parking,
            self._position(unit),
            self._prediction(),
            sum(u.idle for u in self._units.values()),
            sum(u.accepting for u in self._units.values()),
            len(self._requests),
            gap,
        )
        unit.standby.since_ms = self.now
        self._arm(unit, delay)

    def _arm(self, unit: _Unit, delay: int) -> None:
        idle = unit.standby
        deadline = self.now + delay
        if self.parking.policy != "median":
            deadline = max(deadline, idle.cooldown_until)
        elif self.now < idle.cooldown_until:
            deadline = min(deadline, idle.cooldown_until)
        if self.horizon_ms and deadline >= self.horizon_ms:
            if idle.reason is None:
                idle.reason = "Hold through end of demand window"
            return
        idle.deadline_ms = deadline
        idle.generation += 1
        token = idle.generation
        self._clock.schedule(
            deadline - self.now, Stage.PARK, lambda: self._evaluate(unit, token)
        )

    def _review_later(self, unit: _Unit) -> None:
        # Reassess at the next forecast boundary only during monitored demand.
        if self.horizon_ms and self.parking.policy != "lobby":
            self._arm(
                unit,
                REVIEW_MS
                if self.parking.policy == "median"
                else MINUTE_MS - self.now % MINUTE_MS,
            )

    def _evaluate(self, unit: _Unit, token: int) -> None:
        idle = unit.standby
        if token != idle.generation or not unit.idle:
            return
        idle.deadline_ms = None
        if self.sensors and not self.sensors.ready(unit.id):
            idle.reason = "Hold · telemetry unavailable"
            self._parking_event(unit, "parking_decision", idle.reason)
            self._review_later(unit)
            return
        position = self._position(unit)
        fleet = tuple(
            self._position(u)
            for u in self._units.values()
            if (u.idle and (not self.sensors or self.sensors.ready(u.id)))
            or u.standby.target is not None
        )
        prediction = self._prediction()
        review = None
        if self.parking.policy == "median":
            if idle.cooldown_until > self.now:
                plan = Decision(None, "Hold · empty travel cooldown")
            elif not self.horizon_ms or self._waiting:
                plan = Decision(None, "Hold · service pending or no monitored horizon")
            else:
                fixed = frozenset(
                    u.id
                    for u in self._units.values()
                    if u.standby.target is not None
                    or u.standby.cooldown_until > self.now
                )
                elapsed = (
                    (self.forecast.minute.minute % 5 * MINUTE_MS + self.now % MINUTE_MS)
                    if self.forecast
                    else self.now % (5 * MINUTE_MS)
                )
                plan, review = self.parking.plan(
                    self.now,
                    position,
                    fleet,
                    fixed,
                    self.forecast.parking_outlook() if self.forecast else (),
                    5 * MINUTE_MS - elapsed,
                    self.horizon_ms - self.now,
                )
        elif self.parking.policy == "horizon":
            projections = []
            if not self.sensors:
                for other in self._units.values():
                    if (
                        not other.accepting
                        or not other.car.occupancy
                        or other.car.target is None
                    ):
                        continue
                    # The committed segment is public. Treat its duration plus
                    # the door cycle as a lower bound on availability.
                    projected = self._position(other)
                    delay = (
                        projected.travel(other.car.target)
                        + self.building.open_ms
                        + self.building.dwell_ms
                        + self.building.close_ms
                    )
                    projections.append(
                        replace(projected, floor=other.car.target, available_ms=delay)
                    )
            outlook = self.forecast.parking_outlook() if self.forecast else ()
            plan = choose_horizon(
                self.parking, position, (*fleet, *projections), outlook, idle.previous
            )
            if self._horizon_observer is not None:
                self._horizon_observer(self.now, plan)
        else:
            plan = choose(self.parking, position, fleet, prediction, idle.previous)
        idle.reason = plan.reason
        elapsed = self.now - idle.since_ms
        self._parking_event(
            unit,
            "parking_started" if plan.target is not None else "parking_decision",
            f"{self.parking.policy} · idle {elapsed / 1000:g} s · {plan.reason}",
        )
        if plan.target is None:
            if review is not None:
                self._arm(unit, review)
            else:
                self._review_later(unit)
            return
        idle.target = plan.target
        idle.previous = unit.car.floor
        self._park_segment(unit)

    def _park_segment(self, unit: _Unit) -> None:
        idle = unit.standby
        target = idle.target
        if target is None or not unit.idle:
            return
        stops = self._position(unit).stops
        if target not in stops:
            raise RuntimeError("Ineligible parking target")
        # A passenger can take ownership at the next accessible landing.
        start = unit.car.floor
        direction = 1 if target > start else -1
        landing = next(
            f
            for f in range(start + direction, target + direction, direction)
            if f in stops
        )
        unit.car = unit.car.transition(State.MOVING, landing, floors=stops)
        unit.heading = direction
        self._parking_event(unit, "parking_departed")
        self._after(
            abs(start - landing) * unit.profile.floor_ms, unit, self._parking_landed
        )

    def _parking_landed(self, unit: _Unit) -> None:
        idle = unit.standby
        unit.car = unit.car.transition(State.CLOSED).transition(State.IDLE)
        self._parking_event(unit, "parking_landed")
        idle.cooldown_until = self.now + self.parking.cooldown_seconds * 1000
        self._schedule_dispatch()
        if unit.maintenance.status == "draining":
            self._offline(unit)
            return
        if (
            self.sensors
            and not self.sensors.ready(unit.id)
            and unit.car.floor != idle.target
        ):
            idle.clear()
            idle.since_ms = self.now
            idle.reason = "Hold · awaiting position after landing"
            self._parking_event(unit, "parking_cancelled", idle.reason)
            self._review_later(unit)
            return
        if unit.car.floor == idle.target:
            idle.target = None
            idle.since_ms = self.now
            idle.reason = f"Parked at L{unit.car.floor}"
            if self.horizon_ms and self.parking.policy != "lobby":
                self._clock.schedule(0, Stage.PARK, lambda: self._observe(unit))
        else:
            self._clock.schedule(0, Stage.PARK, lambda: self._park_segment(unit))

    @property
    def maintenance_pending(self) -> bool:
        return any(
            u.maintenance.status in {"scheduled", "draining"}
            or (
                u.maintenance.order is not None
                and u.maintenance.order.end_ms is not None
                and u.maintenance.order.end_ms > self.now
            )
            for u in self._units.values()
        )

    def maintenance_status(self, car_id: str) -> dict:
        return self._units[car_id].maintenance.snapshot()

    def maintain(self, command: MaintenanceCommand) -> None:
        """Validate a control in the current run before scheduling its effects."""
        if isinstance(command, Coverage):
            if command.online == self.feed_online:
                raise ValueError("Hall feed already has that coverage state")
            self._clock.schedule(
                0, Stage.AVAILABILITY, lambda: self._coverage(command.online)
            )
            return
        unit = self._units.get(command.car_id)
        if unit is None:
            raise ValueError("Choose an elevator in this run")
        state = unit.maintenance
        if isinstance(command, Diagnostic):
            reason = anomaly(command, self.building, unit.profile)
            self._clock.schedule(
                0, Stage.AVAILABILITY, lambda: self._diagnose(unit, command, reason)
            )
        elif isinstance(command, Restore):
            if not self._available or state.status not in {"offline", "scheduled"}:
                raise ValueError(
                    "Restore an offline car or cancel scheduled maintenance"
                )
            if state.order and state.order.confirm_fault and state.faults:
                raise ValueError(
                    "Clear the diagnostic alerts before restoring this car"
                )
            self._clock.schedule(0, Stage.AVAILABILITY, lambda: self._restore_car(unit))
        else:
            start = self.now if command.start_ms is None else command.start_ms
            if state.status != "in_service":
                raise ValueError(
                    "Elevator already has a maintenance order or is offline"
                )
            if command.confirm_fault and not state.faults:
                raise ValueError("There is no diagnostic alert to confirm")
            if start < self.now or (
                command.end_ms is not None and command.end_ms <= start
            ):
                raise ValueError(
                    "Maintenance must start now or later and end after its start"
                )
            order = command.model_copy(update={"start_ms": start})
            # Register the order before returning to allow deterministic conflicts.
            state.order = order
            state.status = "scheduled"
            state.since_ms = self.now
            if start > self.now:
                self._maintenance_event(
                    unit,
                    "maintenance_scheduled",
                    f"{order.reason} · starts at {start} ms",
                )
            self._clock.schedule(
                start - self.now,
                Stage.AVAILABILITY,
                lambda: self._withdraw(unit, order),
            )
            if order.end_ms is not None:
                self._clock.schedule(
                    order.end_ms - self.now,
                    Stage.AVAILABILITY,
                    lambda: self._end_order(unit, order),
                )

    def _coverage(self, online: bool) -> None:
        if self.feed_online == online:
            return
        self.feed_online = online
        self._feed_since = self.now
        if self.forecast:
            self.forecast.coverage(min(self.now, self.horizon_ms), online)
        self._maintenance_event(
            None,
            "hall_feed_restored" if online else "hall_feed_unavailable",
            "Hall-call observation available"
            if online
            else "Hall-call observations are incomplete",
        )

    def _diagnose(self, unit: _Unit, sample: Diagnostic, reason: str | None) -> None:
        faults = unit.maintenance.faults
        if self.sensors and sample.signal == "sensor_link":
            if reason:
                self.sensors.disconnected.add(unit.id)
            else:
                self.sensors.disconnected.discard(unit.id)
                self._sample(
                    Event(
                        self._next_seq,
                        self.now,
                        "reconnect",
                        None,
                        unit.car,
                        car_id=unit.id,
                    )
                )
        if reason is not None:
            faults[sample.signal] = reason
            kind = "fault_suspected"
        elif faults.pop(sample.signal, None) is not None:
            kind = "fault_cleared"
        else:
            kind = "diagnostic_normal"
        self._maintenance_event(
            unit, kind, f"{sample.signal} · {reason or f'reading {sample.reading:g}'}"
        )

    def _withdraw(self, unit: _Unit, order: Withdraw) -> None:
        if unit.maintenance.order is not order:
            return
        if order.confirm_fault and not unit.maintenance.faults:
            # A diagnostic ahead of this command cleared the last alert.
            self._restore_car(unit)
            return
        unit.maintenance.status = "draining"
        unit.maintenance.since_ms = self.now
        self._maintenance_event(
            unit,
            "fault_confirmed" if order.confirm_fault else "maintenance_withdrawal",
            order.reason,
        )
        if unit.standby.deadline_ms is not None or unit.standby.target is not None:
            self._parking_event(
                unit, "parking_cancelled", "Elevator withdrawn from service"
            )
        unit.standby.clear()
        if unit.active and unit.boarded_at is None:
            call = unit.active_call
            assert call is not None
            unit.pickup_released = True
            self._emit(
                "pickup_released", unit.active, unit=unit, reason="Elevator withdrawn"
            )
            if self.fleet_dispatch:
                self._requests[call.request_id] = unit.active
                self._waiting[call.request_id] = Ticket(
                    call, frozenset(), unit.active.urgent
                )
            else:
                self._reject(unit.active)
        self._eligibility_changed = True
        if unit.car.state is State.IDLE:
            self._offline(unit)
        self._schedule_dispatch()

    def _offline(self, unit: _Unit) -> None:
        assert (
            unit.car.state is State.IDLE
            and unit.car.occupancy == 0
            and unit.active is None
        )
        state = unit.maintenance
        state.status = "offline"
        state.since_ms = self.now
        unit.car = replace(unit.car, available=False)
        assert state.order is not None
        self._maintenance_event(unit, "maintenance_started", state.order.reason)
        if state.order.end_ms is not None and state.order.end_ms <= self.now:
            self._restore_car(unit)

    def _end_order(self, unit: _Unit, order: Withdraw) -> None:
        if unit.maintenance.order is order and unit.maintenance.status == "offline":
            self._restore_car(unit)

    def _restore_car(self, unit: _Unit) -> None:
        state = unit.maintenance
        if state.status not in {"scheduled", "offline"}:
            return
        # Earlier diagnostics in this tick may have invalidated the request.
        if state.order and state.order.confirm_fault and state.faults:
            self._maintenance_event(
                unit, "maintenance_restore_blocked", "Clear active diagnostic alerts"
            )
            return
        cancelled = state.status == "scheduled"
        state.order = None
        state.status = "in_service"
        state.since_ms = self.now
        unit.car = replace(unit.car, available=True)
        self._maintenance_event(
            unit, "maintenance_cancelled" if cancelled else "maintenance_ended"
        )
        self._eligibility_changed = True
        self._schedule_dispatch()
        if not cancelled:
            self._clock.schedule(0, Stage.PARK, lambda: self._observe(unit))

    def _maintenance_event(
        self, unit: _Unit | None, kind: str, reason: str | None = None
    ) -> None:
        self._events.append(
            Event(
                self._next_seq,
                self.now,
                kind,
                None,
                unit.car if unit else self.car,
                car_id=unit.id if unit else None,
                source="maintenance",
                reason=reason,
            )
        )
        self._next_seq += 1

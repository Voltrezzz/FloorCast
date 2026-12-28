"""Headless, single-writer simulation with non-preemptive service per car."""

import re
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, get_args

from .clock import Clock, Stage, milliseconds
from .config import Building, Elevator, Group, Role
from .dispatch import IdleCar, Ticket, dispatch
from .domain import Car, Event, HallCall, Request, State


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
    active: Request | None = None
    boarded_at: int | None = None
    heading: int = 1
    trips: int = 0

    @property
    def idle(self) -> bool:
        return (
            self.active is None
            and self.car.available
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
    ):
        if type(available) is not bool:
            raise ValueError("Availability must be boolean")
        self._available = available
        self.building = Building() if building is None else building
        if self.building.cars and policy is not FCFS:
            raise ValueError("Select a fleet policy on the building")
        self._policy_factory = policy
        self.reset()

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
            )
            for i, profile in enumerate(self.building.fleet, 1)
        }
        self._waiting: dict[str, Ticket] = {}
        self._scheduled = False
        self._policy = self._policy_factory()
        self._calls: list[HallCall] = []
        self._events: list[Event] = []
        self._next_seq = 0
        self._ids: set[str] = set()
        self._requests: dict[str, Request] = {}
        self._pending = 0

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
        return self._pending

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
        batch = tuple(self._events)
        self._events.clear()
        return batch

    def advance_until_idle(self, until_ms: int) -> tuple[Event, ...]:
        """Stop at final door closure even when a playback tick spans several trips."""
        if self._clock.paused or until_ms < self.now:
            return self.advance(until_ms)
        milliseconds(until_ms)
        events = []
        while self.pending and (
            self.now < until_ms or self._clock.next_deadline == self.now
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
        if not self.building.cars and (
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
                unit.id if unit and self.building.cars else None,
                reason,
            )
        )
        self._next_seq += 1

    def _arrive(self, request: Request) -> None:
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
        if self.building.cars:
            allowed = frozenset(
                u.id for u in self._units.values() if self._compatible(u, request)
            )
            if not allowed:
                self._clock.schedule(0, Stage.SERVICE, lambda: self._reject(request))
                return
            self._waiting[call.request_id] = Ticket(call, allowed, request.urgent)
        else:
            self._policy.observe(call)
        self._requests[call.request_id] = request
        self._schedule_dispatch()

    def _reject(self, request: Request) -> None:
        self._emit("unserved", request, reason="No eligible elevator")
        self._pending -= 1

    def _compatible(self, unit: _Unit, request: Request) -> bool:
        """Safety boundary. Neither private landing nor party size reaches ranking."""
        stops = (request.origin, request.destination)
        profile = unit.profile
        # Synthetic mass assumption for parties without a specified total.
        load = request.load_kg or 75 * request.count
        return (
            unit.car.available
            and request.count <= profile.capacity
            and load <= profile.rated_kg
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
        if not self.building.cars:
            unit = self._units["E1"]
            call = self._policy.assign(unit.idle)
            if call:
                self._assign(unit, call, None)
            return
        idle = tuple(
            IdleCar(u.id, u.car.floor, u.profile.floor_ms, u.heading, u.trips)
            for u in self._units.values()
            if u.idle
        )
        if not idle or not self._waiting:
            return
        for choice in dispatch(
            self.building.policy, self.now, tuple(self._waiting.values()), idle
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
        self._waiting.pop(call.request_id, None)
        unit.active = self._requests.pop(call.request_id)
        self._emit("assigned", request, unit=unit, reason=reason)
        self._serve(unit, request.origin)

    def _after(self, delay: int, unit: _Unit, action: Callable[[_Unit], None]) -> None:
        self._clock.schedule(delay, Stage.PHYSICAL, lambda: action(unit))

    def _serve(self, unit: _Unit, target: int) -> None:
        distance = abs(target - unit.car.floor)
        if distance:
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
        self._open(unit)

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
        if unit.boarded_at is None:
            if unit.car.floor != trip.origin or not self._compatible(unit, trip):
                raise RuntimeError("Invalid pickup")
            unit.car = unit.car.transfer(trip.count, capacity=unit.profile.capacity)
            unit.boarded_at = self.now
            self._emit("boarded", trip, unit=unit, wait_ms=self.now - trip.time_ms)
        else:
            if unit.car.floor != trip.destination:
                raise RuntimeError("Invalid exit")
            unit.car = unit.car.transfer(-trip.count, capacity=unit.profile.capacity)
            self._emit("exited", trip, unit=unit, ride_ms=self.now - unit.boarded_at)
            unit.boarded_at = None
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
        if unit.car.occupancy:
            self._serve(unit, unit.trip.destination)
            return
        unit.car = unit.car.transition(State.IDLE)
        self._emit("idle", unit.trip, unit=unit)
        unit.active = None
        unit.trips += 1
        self._pending -= 1
        # Batch all simultaneous releases before choosing the next owners.
        if self.building.cars:
            self._schedule_dispatch()
        else:
            self._dispatch()

"""Headless, single-writer simulation with one non-preemptive FCFS car."""

import re
from collections import deque
from collections.abc import Callable
from typing import Literal

from .clock import Clock, Stage, milliseconds
from .config import Building
from .domain import Car, Event, HallCall, Request, State


class FCFS:
    """Only currently observable calls enter this queue."""

    def __init__(self):
        self._waiting: deque[HallCall] = deque()

    def observe(self, call: HallCall) -> None:
        self._waiting.append(call)

    def assign(self, eligible: bool) -> HallCall | None:
        return self._waiting.popleft() if eligible and self._waiting else None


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
        self._policy_factory = policy
        self.reset()

    def reset(self) -> None:
        """Start a fresh run. Submit the same inputs again for replay."""
        self._clock = Clock()
        self._car = Car(available=self._available)
        self._policy = self._policy_factory()
        self._calls: list[HallCall] = []
        self._events: list[Event] = []
        self._next_seq = 0
        self._ids: set[str] = set()
        self._requests: dict[str, Request] = {}
        self._active: Request | None = None
        self._boarded_at: int | None = None
        self._pending = 0

    @property
    def car(self) -> Car:
        return self._car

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
    ) -> None:
        at = self.now if at_ms is None else milliseconds(at_ms)
        if at < self.now or not self._car.available:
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
        if type(count) is not int or not 1 <= count <= self.building.capacity:
            raise ValueError("Party must fit in the car")
        request = Request(request_id, origin, destination, count, at, source)
        self._ids.add(request_id)
        self._pending += 1
        self._clock.schedule(at - self.now, Stage.CALL, lambda: self._arrive(request))

    def _emit(
        self,
        kind: str,
        request: Request,
        *,
        wait_ms: int | None = None,
        ride_ms: int | None = None,
    ) -> None:
        self._events.append(
            Event(
                self._next_seq,
                self.now,
                kind,
                request.request_id,
                self._car,
                wait_ms,
                ride_ms,
                request.origin if kind == "arrival" else None,
                request.count if kind in {"arrival", "boarded", "exited"} else 0,
                request.destination if kind == "arrival" else None,
                request.source,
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
        self._requests[call.request_id] = request
        self._policy.observe(call)
        self._clock.schedule(0, Stage.SERVICE, self._dispatch)

    def _dispatch(self) -> None:
        eligible = (
            self._car.available
            and self._car.state is State.IDLE
            and not self._car.occupancy
        )
        call = self._policy.assign(eligible)
        if call is None:
            return
        self._active = self._requests.pop(call.request_id)
        self._emit("assigned", self._active)
        self._serve(call.origin)

    @property
    def _trip(self) -> Request:
        if self._active is None:
            raise RuntimeError("No active trip")
        return self._active

    def _after(self, delay: int, action: Callable[[], None]) -> None:
        self._clock.schedule(delay, Stage.PHYSICAL, action)

    def _serve(self, target: int) -> None:
        distance = abs(target - self._car.floor)
        if distance:
            self._car = self._car.transition(
                State.MOVING, target, floors=self.building.floor_numbers
            )
            self._emit("departed", self._trip)
            self._after(distance * self.building.floor_ms, self._land)
        else:
            self._open()

    def _land(self) -> None:
        self._car = self._car.transition(State.CLOSED)
        self._emit("landed", self._trip)
        self._open()

    def _open(self) -> None:
        self._car = self._car.transition(State.OPENING)
        self._emit("opening", self._trip)
        self._after(self.building.open_ms, self._opened)

    def _opened(self) -> None:
        self._car = self._car.transition(State.OPEN)
        self._emit("open", self._trip)
        self._clock.schedule(0, Stage.SERVICE, self._transfer)

    def _transfer(self) -> None:
        trip = self._trip
        if self._boarded_at is None:
            self._car = self._car.transfer(trip.count, capacity=self.building.capacity)
            self._boarded_at = self.now
            self._emit("boarded", trip, wait_ms=self.now - trip.time_ms)
        else:
            self._car = self._car.transfer(-trip.count, capacity=self.building.capacity)
            self._emit("exited", trip, ride_ms=self.now - self._boarded_at)
            self._boarded_at = None
        self._after(self.building.dwell_ms, self._close)

    def _close(self) -> None:
        self._car = self._car.transition(State.CLOSING)
        self._emit("closing", self._trip)
        self._after(self.building.close_ms, self._closed)

    def _closed(self) -> None:
        self._car = self._car.transition(State.CLOSED)
        self._emit("closed", self._trip)
        self._clock.schedule(0, Stage.SERVICE, self._continue_trip)

    def _continue_trip(self) -> None:
        if self._car.occupancy:
            self._serve(self._trip.destination)
            return
        self._car = self._car.transition(State.IDLE)
        self._emit("idle", self._trip)
        self._active = None
        self._pending -= 1
        self._dispatch()

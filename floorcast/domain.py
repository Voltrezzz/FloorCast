"""Immutable records for the residential fixture and conventional dispatcher."""

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Literal

from .config import Group, Role

FLOORS = (0, 1, 2)
CAPACITY = 1


class State(StrEnum):
    IDLE = "idle"
    MOVING = "moving"
    OPENING = "opening"
    OPEN = "open"
    CLOSING = "closing"
    CLOSED = "closed"


TRANSITIONS = {
    State.IDLE: (State.MOVING, State.OPENING),
    State.MOVING: (State.CLOSED,),
    State.OPENING: (State.OPEN,),
    State.OPEN: (State.CLOSING,),
    State.CLOSING: (State.CLOSED,),
    State.CLOSED: (State.MOVING, State.OPENING, State.IDLE),
}


@dataclass(frozen=True)
class Car:
    available: bool = True
    floor: int = 0
    state: State = State.IDLE
    target: int | None = None
    occupancy: int = 0

    def transition(
        self,
        state: State,
        target: int | None = None,
        *,
        floors: tuple[int, ...] = FLOORS,
    ) -> "Car":
        if (
            not isinstance(state, State)
            or not self.available
            or state not in TRANSITIONS[self.state]
        ):
            raise ValueError("Invalid car transition")
        if state is State.MOVING:
            if type(target) is not int or target not in floors or target == self.floor:
                raise ValueError("Invalid travel target")
        elif target is not None:
            raise ValueError("Only a moving car has a target")
        if state is State.IDLE and self.occupancy:
            raise ValueError("Cannot idle with passengers")
        floor = self.target if self.target is not None else self.floor
        return replace(self, state=state, floor=floor, target=target)

    def transfer(self, change: int, *, capacity: int = CAPACITY) -> "Car":
        occupancy = self.occupancy + change
        if (
            not self.available
            or self.state is not State.OPEN
            or type(change) is not int
            or change == 0
            or not 0 <= occupancy <= capacity
        ):
            raise ValueError("Invalid transfer")
        return replace(self, occupancy=occupancy)


@dataclass(frozen=True)
class Request:
    request_id: str
    origin: int
    destination: int
    count: int
    time_ms: int
    source: Literal["manual", "synthetic"] = "manual"

    role: Role = "passenger"
    group: Group | None = None
    urgent: bool = False
    load_kg: int | None = None


@dataclass(frozen=True)
class HallCall:
    seq: int
    time_ms: int
    request_id: str
    origin: int
    direction: Literal["up", "down"]
    version: int = 1
    kind: str = "hall_call"
    building_id: str = "residential"
    run_id: str = "fixture"


@dataclass(frozen=True)
class Event:
    seq: int
    time_ms: int
    kind: str
    request_id: str | None
    car: Car
    wait_ms: int | None = None
    ride_ms: int | None = None
    origin: int | None = None
    count: int = 0
    destination: int | None = None
    source: Literal["manual", "synthetic", "parking", "maintenance", "sensor"] = (
        "manual"
    )
    car_id: str | None = None
    reason: str | None = None

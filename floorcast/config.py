"""Versioned configuration shared by the simulator and viewer."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=48)
]


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")


class Floor(Settings):
    number: int = Field(ge=-5, le=24)
    purpose: Label
    occupants: int = Field(default=0, ge=0, le=500)


class Building(Settings):
    name: Label = "Residential block"
    floors: tuple[Floor, ...] = Field(
        default=(
            Floor(number=0, purpose="Lobby"),
            Floor(number=1, purpose="Residential", occupants=24),
            Floor(number=2, purpose="Residential", occupants=24),
        ),
        strict=False,
        min_length=2,
        max_length=20,
    )
    floor_height_cm: int = Field(default=360, ge=300, le=600)
    capacity: int = Field(default=1, ge=1, le=24)
    floor_ms: int = Field(default=2000, ge=500, le=15000)
    open_ms: int = Field(default=1000, ge=200, le=10000)
    dwell_ms: int = Field(default=1000, ge=200, le=10000)
    close_ms: int = Field(default=1000, ge=200, le=10000)

    @model_validator(mode="after")
    def contiguous_grounded_floors(self):
        numbers = self.floor_numbers
        if 0 not in numbers or numbers != tuple(
            range(numbers[0], numbers[0] + len(numbers))
        ):
            raise ValueError(
                "Floors must be sorted and consecutive, with ground floor 0"
            )
        return self

    @property
    def floor_numbers(self) -> tuple[int, ...]:
        return tuple(floor.number for floor in self.floors)


class Demand(Settings):
    mode: Literal["manual", "automatic", "hybrid"] = "manual"
    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    starts_at: str = "2026-01-05T08:00"
    minutes: int = Field(default=15, ge=1, le=1440)
    trips_per_person_hour: float = Field(default=0.4, ge=0, le=2)
    max_party: int = Field(default=1, ge=1, le=24)

    @model_validator(mode="after")
    def valid_local_time(self):
        if (
            len(self.starts_at) != 16
            or self.start().isoformat(timespec="minutes") != self.starts_at
        ):
            raise ValueError("Use a local date and time in YYYY-MM-DDTHH:MM format")
        if not 2000 <= self.start().year <= 2099:
            raise ValueError("Year must be between 2000 and 2099")
        return self

    def start(self) -> datetime:
        return datetime.fromisoformat(self.starts_at)

    @property
    def horizon_ms(self) -> int:
        return self.minutes * 60_000


class Scenario(Settings):
    schema_version: Literal[1] = 1
    building: Building = Building()
    demand: Demand = Demand()

    @model_validator(mode="after")
    def party_fits(self):
        if (
            self.demand.mode != "manual"
            and self.demand.max_party > self.building.capacity
        ):
            raise ValueError("Maximum synthetic party size exceeds cabin capacity")
        return self

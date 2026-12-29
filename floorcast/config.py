"""Versioned configuration shared by the simulator and viewer."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=48)
]


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")


Role = Literal["passenger", "staff"]
Group = Literal[
    "passenger", "staff", "service", "express", "medical", "freight", "custom"
]
Category = Literal[
    "residential", "hospital", "office", "mall", "hotel", "education", "custom"
]
Policy = Literal["group", "nearest", "directional", "fcfs"]


class Elevator(Settings):
    capacity: int = Field(default=1, ge=1, le=24)
    rated_kg: int = Field(default=1000, ge=1, le=10000)
    floor_ms: int = Field(default=2000, ge=500, le=15000)
    start: int = 0
    group: Group = "passenger"
    roles: tuple[Role, ...] = Field(
        default=("passenger", "staff"), strict=False, min_length=1, max_length=2
    )
    floors: tuple[int, ...] | None = Field(
        default=None, strict=False, min_length=2, max_length=20
    )
    available: bool = True

    @model_validator(mode="after")
    def distinct_permissions(self):
        if len(set(self.roles)) != len(self.roles):
            raise ValueError("Duplicate passenger role")
        if self.floors is not None and (
            len(set(self.floors)) != len(self.floors) or self.start not in self.floors
        ):
            raise ValueError("Choose distinct stops including the starting floor")
        return self


class Floor(Settings):
    staff_only: bool = False
    number: int = Field(ge=-5, le=24)
    purpose: Label
    occupants: int = Field(default=0, ge=0, le=500)


class Building(Settings):
    category: Category = "residential"
    cars: tuple[Elevator, ...] = Field(default=(), strict=False, max_length=4)
    policy: Policy = "group"
    engine: Literal["legacy", "collective"] = "legacy"
    sweep_to_terminal: bool = False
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
        for car in self.cars:
            if car.start not in numbers or not set(car.floors or ()).issubset(numbers):
                raise ValueError("Elevator stops must belong to the building")
        if not self.cars and (
            self.policy != "group" or any(f.staff_only for f in self.floors)
        ):
            raise ValueError(
                "Configure a fleet for dispatch policies or restricted floors"
            )
        return self

    @property
    def fleet(self) -> tuple[Elevator, ...]:
        return self.cars or (
            Elevator(capacity=self.capacity, floor_ms=self.floor_ms, rated_kg=10000),
        )

    @property
    def max_capacity(self) -> int:
        return max(c.capacity for c in self.fleet)

    @property
    def floor_numbers(self) -> tuple[int, ...]:
        return tuple(floor.number for floor in self.floors)


class TrafficPeriod(Settings):
    days: Literal["daily", "weekdays", "weekends"] = "daily"
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=1, le=24)
    multiplier: float = Field(ge=0, le=10)
    origin: Label | None = None
    destination: Label | None = None
    preference: float = Field(default=6, ge=1, le=100)

    def applies(self, at: datetime) -> bool:
        day = "weekdays" if at.weekday() < 5 else "weekends"
        return (
            self.days in ("daily", day) and self.start_hour <= at.hour < self.end_hour
        )


class Demand(Settings):
    mode: Literal["manual", "automatic", "hybrid"] = "manual"
    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    starts_at: str = "2026-01-05T08:00"
    minutes: int = Field(default=15, ge=1, le=1440)
    trips_per_person_hour: float = Field(default=0.4, ge=0, le=2)
    max_party: int = Field(default=1, ge=1, le=24)

    periods: tuple[TrafficPeriod, ...] = Field(default=(), strict=False, max_length=24)
    off_peak: float = Field(default=1, ge=0, le=10)
    staff_share: float = Field(default=0, ge=0, le=1)
    medical_share: float = Field(default=0, ge=0, le=1)
    urgent_share: float = Field(default=0, ge=0, le=1)

    @model_validator(mode="after")
    def valid_periods(self):
        for i, period in enumerate(self.periods):
            if period.end_hour <= period.start_hour:
                raise ValueError("Each period must end after it starts")
            for other in self.periods[:i]:
                if period.days != other.days and "daily" not in (
                    period.days,
                    other.days,
                ):
                    continue
                if (
                    period.start_hour < other.end_hour
                    and other.start_hour < period.end_hour
                ):
                    raise ValueError("Traffic periods overlap")
        return self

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


class History(Settings):
    dataset_id: int = Field(ge=1, le=2**53 - 1)
    version: int = Field(ge=1, le=10000)
    timezone: Label = "UTC"


RUSH_HALF_LIFE = 28 * 24 * 60


class Learning(Settings):
    # Omit legacy defaults so historical config digests and exports stay stable.
    version: Literal["demand-v1", "demand-v2"] = Field(
        default="demand-v1", exclude_if=lambda v: v == "demand-v1"
    )
    cold_start: Literal["pure", "prior"] = "pure"
    prior_strength: float = Field(default=3, ge=0.1, le=100)
    prior_calls_hour: float = Field(default=30, ge=0.1, le=6000)
    half_life_minutes: int = Field(
        default_factory=lambda data: (
            RUSH_HALF_LIFE if data["version"] == "demand-v2" else 30
        ),
        ge=1,
        le=RUSH_HALF_LIFE,
    )
    history: History | None = None


class Parking(Settings):
    horizon_version: Literal["horizon-v1", "horizon-v2"] = Field(
        default="horizon-v1", exclude_if=lambda v: v == "horizon-v1"
    )
    policy: Literal["last", "lobby", "immediate", "fixed", "adaptive", "horizon"] = (
        "last"
    )
    idle_seconds: int = Field(default=180, ge=1, le=3600)
    min_seconds: int = Field(default=30, ge=1, le=3600)
    max_seconds: int = Field(default=360, ge=1, le=3600)
    cooldown_seconds: int = Field(default=120, ge=0, le=3600)
    move_cost: float = Field(default=0.25, ge=0, le=5)
    min_benefit_ms: int = Field(default=500, ge=0, le=60000)
    hysteresis_ms: int = Field(default=750, ge=0, le=60000)

    @model_validator(mode="after")
    def valid_bounds(self):
        if self.min_seconds > self.max_seconds or (
            self.policy == "adaptive"
            and not self.min_seconds <= self.idle_seconds <= self.max_seconds
        ):
            raise ValueError("Check minimum, default and maximum parking delays")
        return self


Probability = Annotated[float, Field(ge=0, le=1)]


class Sensors(Settings):
    enabled: bool = False
    seed: int = Field(default=17, ge=0, le=2**32 - 1)
    miss: Probability = 0.05
    reverse: Probability = 0.01
    false_positive: Probability = 0.02
    outage: Probability = 0
    delay_ms: int = Field(default=0, ge=0, le=60000)
    average_kg: float = Field(default=75, ge=20, le=200)
    noise_kg: float = Field(default=5, ge=0, le=500)
    cargo_kg: float = Field(default=0, ge=0, le=1000)
    counter: bool = True
    depth: bool = True
    load: bool = True
    lobby: bool = True
    telemetry: bool = True


class Scenario(Settings):
    sensors: Sensors = Sensors()
    parking: Parking = Parking()
    learning: Learning = Learning()
    schema_version: Literal[1] = 1
    building: Building = Building()
    demand: Demand = Demand()

    @model_validator(mode="after")
    def party_fits(self):
        if (
            self.demand.medical_share or self.demand.staff_share
        ) and not self.building.cars:
            raise ValueError("Medical or staff traffic requires an explicit fleet")
        if (
            self.demand.mode != "manual"
            and self.demand.max_party > self.building.max_capacity
        ):
            raise ValueError("Maximum synthetic party size exceeds cabin capacity")
        return self

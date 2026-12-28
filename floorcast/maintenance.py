"""Simulated service controls and rules for diagnostic observations."""

from dataclasses import dataclass, field
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from .config import Building, Elevator, Settings

Time = Annotated[int, Field(ge=0, le=2**53 - 1)]
CarID = Literal["E1", "E2", "E3", "E4"]
Fault = Literal[
    "heartbeat",
    "travel",
    "door",
    "floor",
    "sensor_link",
    "occupancy",
    "inactivity",
    "load",
]


class Withdraw(Settings):
    kind: Literal["withdraw"] = "withdraw"
    car_id: CarID
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ]
    start_ms: Time | None = None
    end_ms: Time | None = None
    confirm_fault: bool = False

    @model_validator(mode="after")
    def validate_confirmation(self):
        if self.confirm_fault and (
            self.start_ms is not None or self.end_ms is not None
        ):
            raise ValueError(
                "Confirm a fault now and restore it after clearing the alert"
            )
        return self


class Restore(Settings):
    kind: Literal["restore"] = "restore"
    car_id: CarID


class Diagnostic(Settings):
    kind: Literal["diagnostic"] = "diagnostic"
    car_id: CarID
    signal: Fault
    reading: float = Field(allow_inf_nan=False, ge=-3_600_000, le=3_600_000)
    reference_count: int | None = Field(default=None, ge=0, le=24)

    @model_validator(mode="after")
    def occupancy_reference(self):
        if self.reference_count is not None and self.signal != "occupancy":
            raise ValueError("A reference count applies only to occupancy samples")
        return self


class Coverage(Settings):
    kind: Literal["coverage"] = "coverage"
    online: bool


MaintenanceCommand = Annotated[
    Withdraw | Restore | Diagnostic | Coverage, Field(discriminator="kind")
]


@dataclass
class Maintenance:
    """Availability intent is separate from the car's physical state."""

    status: Literal["in_service", "scheduled", "draining", "offline"]
    order: Withdraw | None = None
    since_ms: int = 0
    faults: dict[Fault, str] = field(default_factory=dict)

    def snapshot(self) -> dict:
        return {
            "status": self.status,
            "since_ms": self.since_ms,
            "reason": self.order.reason if self.order else None,
            "start_ms": self.order.start_ms if self.order else None,
            "end_ms": self.order.end_ms if self.order else None,
            "confirmed_fault": bool(self.order and self.order.confirm_fault),
            "faults": self.faults.copy(),
        }


def anomaly(sample: Diagnostic, building: Building, profile: Elevator) -> str | None:
    """Classify observations without access to true occupancy or car coordinates."""
    x = sample.reading
    # Time-based diagnostics receive elapsed milliseconds or overrun relative
    # to a commanded deadline. The thresholds are simulator assumptions.
    match sample.signal:
        case "heartbeat":
            invalid, rule = x > 5_000, "heartbeat age over 5000 ms"
        case "travel":
            invalid, rule = x > 2_000, "travel overrun over 2000 ms"
        case "door":
            invalid, rule = x > 1_000, "door overrun over 1000 ms"
        case "floor":
            invalid, rule = (
                x not in building.floor_numbers,
                "floor reading outside building stops",
            )
        case "sensor_link":
            if x not in (0, 1):
                raise ValueError("Use 0 or 1 for the sensor link")
            invalid, rule = x == 0, "sensor communication lost"
        case "occupancy":
            invalid, rule = (
                not x.is_integer() or not 0 <= x <= profile.capacity,
                "occupancy outside cabin limits",
            )
            if not invalid and sample.reference_count is not None:
                if sample.reference_count > profile.capacity:
                    raise ValueError("Reference count must fit the cabin")
                invalid, rule = (
                    x != sample.reference_count,
                    "occupancy differs from reference count",
                )
        case "inactivity":
            invalid, rule = x > 10_000, "command progress silent over 10000 ms"
        case "load":
            invalid, rule = not 0 <= x <= profile.rated_kg, "load outside rated mass"
    if sample.signal in ("heartbeat", "inactivity") and x < 0:
        raise ValueError("Elapsed time must be nonnegative")
    return f"{rule} · reading {x:g}" if invalid else None

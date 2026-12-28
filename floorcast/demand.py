"""Exogenous arrivals from a seed and simulated calendar, independent of dispatch."""

from datetime import timedelta
from random import Random

from .config import Scenario
from .domain import Request

MAX_REQUESTS = 1000
HOUR_MS = 3_600_000


def generate(scenario: Scenario) -> tuple[Request, ...]:
    settings = scenario.demand
    if settings.mode == "manual" or not settings.trips_per_person_hour:
        return ()
    building = scenario.building
    floors = building.floor_numbers
    residential = building.category == "residential" and not settings.periods
    purposes = [f.purpose.casefold() for f in building.floors]
    # Service attributes have their own stream so priority edits preserve traffic.
    service_rng = Random(f"service/{settings.seed}")
    population = [floor.occupants for floor in scenario.building.floors]
    if not sum(population):
        return ()
    rng = Random(settings.seed)
    start = settings.start()
    ground = floors.index(0)
    parking = next(
        (
            index
            for index, floor in enumerate(scenario.building.floors)
            if floor.number < 0 and floor.purpose.casefold() == "parking"
        ),
        ground,
    )
    people = sum(population)
    arrivals = []
    offset = 0
    while offset < settings.horizon_ms:
        local = start + timedelta(milliseconds=offset)
        boundary = min(offset + (60 - local.minute) * 60_000, settings.horizon_ms)
        weekday = local.weekday() < 5
        period = next((p for p in settings.periods if p.applies(local)), None)
        morning = residential and weekday and 7 <= local.hour < 10
        evening = residential and weekday and 17 <= local.hour < 21
        rate_factor = (
            1.5
            if morning or evening
            else 0.18
            if local.hour < 6 or local.hour >= 23
            else 0.7
            if weekday
            else 0.9
        )
        if not residential:
            rate_factor = period.multiplier if period else settings.off_peak
        rate = people * settings.trips_per_person_hour * rate_factor / HOUR_MS
        if rate == 0:
            offset = boundary
            continue
        timestamp = offset + gap_ms(rng, rate, boundary - offset)
        while timestamp < boundary:
            if len(arrivals) >= MAX_REQUESTS:
                raise ValueError(
                    "Synthetic demand exceeds 1000 requests. Reduce rate, population or duration."
                )
            origins = population.copy()
            if morning:
                for index, floor in enumerate(floors):
                    if floor > 0:
                        origins[index] *= 4
            elif evening:
                origins[ground] *= 4
                if parking != ground:
                    origins[parking] *= 4
            if period and period.origin:
                for i, purpose in enumerate(purposes):
                    if purpose == period.origin.casefold():
                        origins[i] *= period.preference
            origin = rng.choices(range(len(floors)), origins)[0]
            weights = [max(1, floor.occupants) for floor in scenario.building.floors]
            if morning and floors[origin] > 0:
                weights[ground] *= 30
                if parking != ground:
                    weights[parking] *= 15
            if period and period.destination:
                for i, purpose in enumerate(purposes):
                    if purpose == period.destination.casefold():
                        weights[i] *= period.preference
            medical = service_rng.random() < settings.medical_share
            staff = medical or service_rng.random() < settings.staff_share
            if building.category != "residential":
                # Staff-only origins already contain authorized occupants.
                staff = staff or building.floors[origin].staff_only
                if not staff:
                    for i, level in enumerate(building.floors):
                        if level.staff_only:
                            weights[i] = 0
            weights[origin] = 0
            if not any(weights):
                timestamp += gap_ms(rng, rate, boundary - timestamp)
                continue
            destination = rng.choices(range(len(floors)), weights)[0]
            party = rng.randint(1, min(settings.max_party, population[origin]))
            population[origin] -= party
            population[destination] += party
            arrivals.append(
                Request(
                    f"auto-{len(arrivals)}",
                    floors[origin],
                    floors[destination],
                    party,
                    timestamp,
                    source="synthetic",
                    role="staff" if staff else "passenger",
                    group="medical"
                    if medical
                    else (
                        "staff" if staff and building.category == "hospital" else None
                    ),
                    urgent=medical and service_rng.random() < settings.urgent_share,
                )
            )
            timestamp += gap_ms(rng, rate, boundary - timestamp)
        offset = boundary
    return tuple(arrivals)


def gap_ms(rng: Random, rate: float, remaining: int) -> int:
    # Clamp gaps outside the active rate window before converting to integer.
    return max(1, round(min(rng.expovariate(rate), remaining)))

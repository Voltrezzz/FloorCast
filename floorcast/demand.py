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
    floors = scenario.building.floor_numbers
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
        morning = weekday and 7 <= local.hour < 10
        evening = weekday and 17 <= local.hour < 21
        rate_factor = (
            1.5
            if morning or evening
            else 0.18
            if local.hour < 6 or local.hour >= 23
            else 0.7
            if weekday
            else 0.9
        )
        rate = people * settings.trips_per_person_hour * rate_factor / HOUR_MS
        if rate == 0:
            return ()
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
            origin = rng.choices(range(len(floors)), origins)[0]
            weights = [max(1, floor.occupants) for floor in scenario.building.floors]
            if morning and floors[origin] > 0:
                weights[ground] *= 30
                if parking != ground:
                    weights[parking] *= 15
            weights[origin] = 0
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
                )
            )
            timestamp += gap_ms(rng, rate, boundary - timestamp)
        offset = boundary
    return tuple(arrivals)


def gap_ms(rng: Random, rate: float, remaining: int) -> int:
    # Clamp gaps outside the active rate window before converting to integer.
    return max(1, round(min(rng.expovariate(rate), remaining)))

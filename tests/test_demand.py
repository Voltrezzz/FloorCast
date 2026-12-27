from collections import Counter

import pytest
from pydantic import ValidationError

from floorcast.config import Building, Demand, Floor, Scenario
from floorcast.demand import generate
from floorcast.simulation import FCFS, Simulation


class MostRecent(FCFS):
    def assign(self, eligible):
        return self._waiting.pop() if eligible and self._waiting else None


def test_seeded_inputs_are_independent_of_policy_and_population_is_conserved():
    building = Building(
        floors=(Floor(number=-1, purpose="Parking"), *Building().floors),
        capacity=3,
        floor_ms=7000,
    )
    config = Scenario(
        building=building,
        demand=Demand(
            mode="hybrid",
            seed=25,
            minutes=5,
            trips_per_person_hour=2,
            max_party=3,
        ),
    )
    arrivals = generate(config)
    assert len(arrivals) > 5
    assert arrivals == generate(config)
    other = config.model_copy(
        update={"demand": config.demand.model_copy(update={"seed": 26})}
    )
    assert arrivals != generate(other)
    assert any(trip.destination == -1 for trip in arrivals)
    assert any(trip.count > 1 for trip in arrivals)
    population = Counter({floor.number: floor.occupants for floor in building.floors})
    for trip in arrivals:
        assert trip.origin != trip.destination
        assert 0 <= trip.time_ms < config.demand.horizon_ms
        assert trip.count <= min(population[trip.origin], building.capacity)
        population[trip.origin] -= trip.count
        population[trip.destination] += trip.count
    assert sum(population.values()) == 48

    boarded = []
    for policy in (FCFS, MostRecent):
        sim = Simulation(building=building, policy=policy)
        for trip in arrivals:
            sim.request(
                trip.request_id,
                trip.origin,
                trip.destination,
                count=trip.count,
                at_ms=trip.time_ms,
            )
        assert not sim.calls
        trace = sim.advance_until_idle(config.demand.horizon_ms + 900_000)
        assert sim.pending == 0
        assert [
            (event.time_ms, event.origin, event.count)
            for event in trace
            if event.kind == "arrival"
        ] == [(trip.time_ms, trip.origin, trip.count) for trip in arrivals]
        boarded.append([event.request_id for event in trace if event.kind == "boarded"])
    assert boarded[0] != boarded[1]


def test_clock_profiles_and_zero_demand():
    weekday = Scenario(demand=Demand(mode="automatic", minutes=150, seed=43))
    weekend = Scenario(
        demand=Demand(
            mode="automatic", minutes=150, seed=43, starts_at="2026-01-10T08:00"
        )
    )
    night = Scenario(
        demand=Demand(
            mode="automatic", minutes=150, seed=43, starts_at="2026-01-05T02:00"
        )
    )
    assert len(generate(weekday)) > len(generate(weekend)) > len(generate(night))
    assert generate(Scenario()) == ()
    assert (
        generate(Scenario(demand=Demand(mode="automatic", trips_per_person_hour=0)))
        == ()
    )
    empty = Building(
        floors=(Floor(number=0, purpose="Lobby"), Floor(number=1, purpose="Custom"))
    )
    assert generate(Scenario(building=empty, demand=weekday.demand)) == ()
    gap = Scenario(demand=Demand(mode="automatic", trips_per_person_hour=1e-300))
    assert generate(gap) == ()


@pytest.mark.parametrize(
    "floors",
    [
        (0, 0),
        (0, 2),
        (1, 2),
        (1, 0),
        (-6, -5, -4, -3, -2, -1, 0),
    ],
)
def test_invalid_floor_order(floors):
    with pytest.raises(ValidationError):
        Building(floors=tuple({"number": n, "purpose": "Floor"} for n in floors))


def test_scenario_round_trip_rejects_invalid_values_and_unbounded_demand():
    scenario = Scenario()
    assert Scenario.model_validate_json(scenario.model_dump_json()) == scenario
    for invalid in (
        {"building": {"capacity": True}},
        {"building": {"floor_ms": 0}},
        {
            "building": {
                "floors": [
                    {"number": 0, "purpose": "Lobby", "occupants": -1},
                    {"number": 1, "purpose": "Residential"},
                ]
            }
        },
        {"demand": {"starts_at": "2026-02-30T08:00"}},
        {"demand": {"mode": "hybrid", "max_party": 2}},
        {"schema_version": 2},
    ):
        with pytest.raises(ValidationError):
            Scenario.model_validate(invalid)
    concentrated = Scenario(
        building=Building(
            floors=(
                Floor(number=0, purpose="Lobby", occupants=500),
                Floor(number=1, purpose="Residential", occupants=500),
            )
        ),
        demand=Demand(mode="automatic", minutes=120, trips_per_person_hour=2),
    )
    with pytest.raises(ValueError, match="exceeds 1000 requests"):
        generate(concentrated)

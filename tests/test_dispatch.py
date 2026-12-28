import pytest

from floorcast.config import Building, Demand, Floor, Scenario
from floorcast.demand import generate
from floorcast.simulation import Simulation


def fleet(*cars, policy="group"):
    return Building(cars=cars, policy=policy)


def assignments(trace):
    return [(e.request_id, e.car_id) for e in trace if e.kind == "assigned"]


def test_joint_assignment_preserves_only_large_car_for_second_party():
    sim = Simulation(building=fleet({"capacity": 3}, {"start": 2}))
    sim.request("solo", 0, 2)
    sim.request("party", 0, 1, count=3)
    assert assignments(sim.advance(0)) == [("solo", "E2"), ("party", "E1")]
    trace = sim.advance_until_idle(60_000)
    assert {e.request_id for e in trace if e.kind == "exited"} == {"solo", "party"}
    assert sim.pending == 0


def test_restricted_origin_cannot_block_other_calls():
    sim = Simulation(building=fleet({"floors": (0, 1)}, {"available": False}))
    sim.request("denied", 2, 0)
    sim.request("ok", 1, 0)
    trace = sim.advance_until_idle(60_000)
    assert assignments(trace) == [("ok", "E1")]
    assert [(e.request_id, e.time_ms) for e in trace if e.kind == "unserved"] == [
        ("denied", 0)
    ]
    assert sim.pending == 0


@pytest.mark.parametrize("policy", ["group", "nearest", "directional"])
def test_authorization_and_urgency_are_independent(policy):
    b = Building(
        cars=(
            {"group": "service", "roles": ["staff"], "capacity": 4, "rated_kg": 180},
            {"floors": [0, 1], "capacity": 3},
        ),
        floors=(
            *Building().floors[:2],
            Floor(number=2, purpose="Lab", staff_only=True),
        ),
        policy=policy,
    )
    sim = Simulation(building=b)
    sim.request("forbidden", 0, 2, urgent=True)
    sim.request("wrong_group", 1, 0, group="service")
    sim.request("overload", 0, 2, role="staff", count=3)
    sim.request("staff", 0, 2, role="staff", group="service", load_kg=180)
    sim.request("priority", 0, 2, role="staff", urgent=True)
    sim.request("public", 1, 0)
    trace = sim.advance_until_idle(100_000)
    assert {e.request_id for e in trace if e.kind == "unserved"} == {
        "forbidden",
        "wrong_group",
        "overload",
    }
    assert assignments(trace) == [("priority", "E1"), ("public", "E2"), ("staff", "E1")]
    assert sim.pending == 0


@pytest.mark.parametrize("policy", ["group", "nearest", "directional"])
def test_aging_and_simultaneous_release(policy):
    sim = Simulation(
        building=fleet({"floor_ms": 15000}, {"floor_ms": 15000}, policy=policy)
    )
    for i in range(4):
        sim.request(str(i), 0, 2)
    sim.request("new", 2, 0, at_ms=102_000, urgent=True)
    sim.request("new2", 2, 0, at_ms=102_000, urgent=True)
    sim.request("old", 0, 1, at_ms=1)
    trace = sim.advance_until_idle(500_000)
    # Round one ends at 36 s, round two ends at 102 s.
    instant = [e for e in trace if e.time_ms == 102_000]
    assert [e.kind for e in instant][:6] == [
        "closed",
        "closed",
        "arrival",
        "arrival",
        "idle",
        "idle",
    ]
    assert "old" in [r for r, _ in assignments(instant)]
    assert len(assignments(instant)) == 2
    assert "aged" in next(
        e.reason for e in trace if e.request_id == "old" and e.kind == "assigned"
    )
    assert len({e.request_id for e in trace if e.kind == "exited"}) == 7


def test_policies_use_distinct_pickup_rules_and_stable_ties():
    def choose(policy):
        sim = Simulation(
            building=fleet(
                {"floor_ms": 4000}, {"start": 2, "floor_ms": 500}, policy=policy
            )
        )
        sim.request("down", 1, 0)
        sim.request("up", 0, 2)
        return assignments(sim.advance(0))

    assert choose("group") == [("down", "E2"), ("up", "E1")]
    assert choose("nearest") == [("down", "E1"), ("up", "E2")]
    assert choose("directional") == [("up", "E1"), ("down", "E2")]


def test_no_hidden_inputs_or_future_labels_reach_dispatch(monkeypatch):
    from floorcast import simulation

    real = simulation.dispatch
    inputs = []

    def inspect(*args):
        inputs.append(args)
        return real(*args)

    monkeypatch.setattr(simulation, "dispatch", inspect)
    for destination in (1, 2):
        sim = Simulation(building=fleet({"capacity": 3}, {"capacity": 3}))
        sim.request("secret", 0, destination, count=destination)
        sim.request("future", 1, 0, at_ms=1, urgent=True)
        sim.advance(0)
    assert len(inputs) == 2 and inputs[0] == inputs[1]
    (ticket,) = inputs[0][2]
    assert set(vars(ticket)) == {"call", "eligible", "urgent"}
    assert ticket.call.request_id == "call-0"
    assert "secret" not in repr(inputs) and "destination" not in repr(inputs)


@pytest.mark.parametrize(
    "options",
    [
        {"role": "admin"},
        {"urgent": 1},
        {"group": "bad"},
        {"load_kg": 0},
        {"load_kg": True},
    ],
)
def test_invalid_service_request_is_atomic(options):
    sim = Simulation(building=fleet({}))
    with pytest.raises(ValueError):
        sim.request("bad", 0, 1, **options)
    assert not sim.pending


@pytest.mark.parametrize(
    "cars",
    [
        [{}] * 5,
        [{"start": 3}],
        [{"floors": [0, 3]}],
        [{"roles": []}],
        [{"floors": [1, 2]}],
        [{"floor_ms": 0}],
        [{"rated_kg": -1}],
    ],
)
def test_invalid_fleets(cars):
    with pytest.raises(ValueError):
        Building(cars=cars)


def test_seeded_trace_replay_and_ownership():
    arrivals = generate(
        Scenario(
            demand=Demand(
                mode="automatic", seed=17, minutes=30, trips_per_person_hour=2
            )
        )
    )
    assert len(arrivals) > 40
    calls = []
    for policy in ("group", "nearest", "directional"):
        sim = Simulation(
            building=fleet(
                {"floor_ms": 9000}, {"start": 2, "floor_ms": 11000}, policy=policy
            )
        )

        def submit(sim):
            for r in arrivals:
                sim.request(r.request_id, r.origin, r.destination, at_ms=r.time_ms)

        submit(sim)
        trace = sim.advance(5_000_000)
        assert sim.pending == 0
        calls.append(sim.calls)
        owners = dict(assignments(trace))
        assert len(owners) == len(arrivals) == len(assignments(trace))
        active = {}
        for event in trace:
            if event.kind == "arrival":
                continue
            assert owners[event.request_id] == event.car_id
            if event.kind == "assigned":
                assert event.car_id not in active
                active[event.car_id] = event.request_id
            if event.kind == "idle":
                assert active.pop(event.car_id) == event.request_id
            assert 0 <= event.car.occupancy <= 1
        assert not active
        sim.reset()
        submit(sim)
        assert (
            tuple(
                e
                for instant in range(0, 5_000_001, 10000)
                for e in sim.advance(instant)
            )
            == trace
        )
    assert calls[0] == calls[1] == calls[2]


def test_no_eligible_fleet_drains_even_when_every_car_is_offline():
    sim = Simulation(building=fleet({"available": False}, {"available": False}))
    sim.request("one", 0, 2, at_ms=100)
    sim.request("two", 1, 0, at_ms=100)
    assert sim.advance_until_idle(99) == ()
    trace = sim.advance_until_idle(200)
    assert [e.kind for e in trace] == ["arrival", "arrival", "unserved", "unserved"]
    assert sim.now == 100 and sim.pending == 0
    assert all(not car.available and not car.occupancy for car in sim.cars.values())


def test_group_matches_exhaustive_search_on_small_fleets():
    from itertools import product
    from random import Random

    from floorcast.dispatch import IdleCar, Ticket, dispatch
    from floorcast.domain import HallCall

    rng = Random(41)
    for _ in range(60):
        cars = tuple(
            IdleCar(
                f"E{i}", rng.randrange(4), rng.choice([500, 2000]), 1, rng.randrange(4)
            )
            for i in range(1, 5)
        )
        calls = tuple(
            Ticket(
                HallCall(i, 0, f"call-{i}", rng.randrange(3), "up"),
                frozenset(c.id for c in cars if rng.randrange(2)),
                False,
            )
            for i in range(4)
        )

        def score(plan, calls=calls):
            picked = [(t, c) for t, c in zip(calls, plan, strict=True) if c]
            return (
                tuple(c is None for c in plan),
                sum(c.distance(t) * c.floor_ms for t, c in picked),
                sum(c.trips for _, c in picked),
                tuple(c.id for _, c in picked),
            )

        options = [[None] + [c for c in cars if c.id in t.eligible] for t in calls]
        valid = (
            plan
            for plan in product(*options)
            if len(set(plan) - {None}) == sum(c is not None for c in plan)
        )
        best = min(valid, key=score)
        assigned = {a.ticket: a.car for a in dispatch("group", 0, calls, cars)}
        assert tuple(assigned.get(t) for t in calls) == best

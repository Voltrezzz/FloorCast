from dataclasses import replace

import pytest

from floorcast.benchmark_metrics import summarize
from floorcast.config import Building, Elevator, Floor, Sensors
from floorcast.domain import Request
from floorcast.maintenance import Withdraw
from floorcast.simulation import Simulation


def fleet():
    return Building(
        engine="collective",
        cars=(
            Elevator(capacity=2, rated_kg=150, floors=(0, 1, 2, 3)),
            Elevator(capacity=3, start=3),
        ),
        floors=tuple(
            Floor(number=n, purpose="Level", staff_only=n == 4) for n in range(5)
        ),
    )


party = Request("split", 0, 3, 3, 0, load_kg=225)


def trace(*, withdraw=False):
    sim = Simulation(building=fleet())
    sim.request("split", 0, 3, count=3, load_kg=225)
    if withdraw:
        sim.maintain(Withdraw(car_id="E2", reason="Test", start_ms=500))
        sim.maintain(Withdraw(car_id="E1", reason="Test", start_ms=1500))
    return sim.advance_until_idle(120_000)


def report(events, **options):
    return summarize(
        fleet(), (party,), events, 0, events[-1].time_ms, 60000, **options
    )["calls"][0]


@pytest.mark.parametrize("withdraw", [False, True])
def test_assignment_belongs_to_boarded_portion(withdraw):
    events = trace(withdraw=withdraw)
    row = report(events)
    assignments = {e.car_id: e.reason for e in events if e.kind == "assigned"}
    assert [(p["car"], p["count"], p["reason"]) for p in row["portions"]] == [
        ("E1", 2, assignments["E1"]),
        *([] if withdraw else [("E2", 1, assignments["E2"])]),
    ]
    assert row["unserved_people"] == int(withdraw)
    if withdraw:
        assert row["reason"] == "No eligible elevator"
        assert row["group"] is None
    legacy = report(events, portion_reasons=False)
    assert all("reason" not in p for p in legacy["portions"])


@pytest.mark.parametrize("kind", ["arrival", "boarded", "exited"])
def test_reject_inconsistent_transfers(kind):
    events = list(trace())
    i = next(i for i, e in enumerate(events) if e.kind == kind)
    events[i] = replace(events[i], count=events[i].count + 1)
    with pytest.raises(ValueError, match="Passenger balance"):
        report(tuple(events))


@pytest.mark.parametrize("seed", [11, 31, 97])
def test_conservation_with_delayed_sensors_and_withdrawal(seed):
    from collections import Counter
    from random import Random

    rng = Random(seed)
    requests = [
        party,
        Request("restricted", 0, 4, 1, 0, load_kg=75),
        Request("staff", 3, 4, 1, 0, role="staff", load_kg=75),
    ]
    for i in range(30):
        a, b = rng.sample(range(4), 2)
        count = rng.randint(1, 3)
        requests.append(
            Request(
                f"r{i}",
                a,
                b,
                count,
                2000 * rng.randint(1, 20),
                load_kg=count * rng.choice([60, 85, 100]),
            )
        )

    def simulate():
        sim = Simulation(
            building=fleet(),
            sensors=Sensors(enabled=True, seed=seed, delay_ms=750, outage=0.2),
        )
        for r in requests:
            sim.request(
                r.request_id,
                r.origin,
                r.destination,
                count=r.count,
                at_ms=r.time_ms,
                role=r.role,
                load_kg=r.load_kg,
            )
        sim.maintain(Withdraw(car_id="E2", reason="Test", start_ms=9500))
        events = sim.advance_until_idle(1_000_000)
        assert not sim.pending
        return events

    events = simulate()
    assert events == simulate()
    by_id = {r.request_id: r for r in requests}
    cars = dict(zip(("E1", "E2"), fleet().fleet))
    arrived, waiting, delivered, rejected = (Counter() for _ in range(4))
    riders = {key: Counter() for key in cars}
    for e in events:
        key, rid = e.car_id, e.request_id
        if e.kind == "arrival":
            arrived[rid] += e.count
            waiting[rid] += e.count
        elif e.kind == "unserved":
            waiting[rid] -= e.count
            rejected[rid] += e.count
        elif e.kind == "boarded":
            r = by_id[rid]
            assert e.car.floor == r.origin
            assert key != "E2" or e.time_ms < 9500
            assert 4 not in (r.origin, r.destination) or (
                key == "E2" and r.role == "staff"
            )
            waiting[rid] -= e.count
            riders[key][rid] += e.count
        elif e.kind == "exited":
            assert e.car.floor == by_id[rid].destination
            riders[key][rid] -= e.count
            delivered[rid] += e.count
        # Delayed samples carry historical car state at acquisition.
        if key in cars and e.source != "sensor":
            cabin = riders[key]
            assert 0 <= cabin.total() == e.car.occupancy <= cars[key].capacity
            assert (
                sum(n * (by_id[i].load_kg // by_id[i].count) for i, n in cabin.items())
                <= cars[key].rated_kg
            )
        for i, n in arrived.items():
            parts = [
                waiting[i],
                delivered[i],
                rejected[i],
                *(c[i] for c in riders.values()),
            ]
            assert min(parts) >= 0 and sum(parts) == n
    assert rejected["restricted"] == 1 and delivered["staff"] == 1
    assert delivered + rejected == Counter({r.request_id: r.count for r in requests})


def test_manifest_versions_preserve_trial_and_legacy_shape():
    from floorcast.benchmarks import Manifest, trial
    from floorcast.config import Demand, Scenario

    def replay(version):
        spec = Manifest(
            version=version,
            scenario=Scenario(building=fleet(), demand=Demand(mode="hybrid")),
        )
        return trial(spec, 11, "collective", (party,), None, None)

    original, previous, current = map(replay, (1, 2, 3))
    assert original["calls"] == previous["calls"]
    assert original["events"] == current["events"]
    assert "unresolved_at_cutoff" not in original["metrics"]
    assert "unresolved_at_cutoff" in current["metrics"]
    reasons = [p.pop("reason") for p in current["calls"][0]["portions"]]
    assert len(set(reasons)) == 2
    assert current == previous


@pytest.mark.parametrize("corruption", ["car", "floor", "wait", "ride", "door"])
def test_reject_invalid_trip_evidence(corruption):
    from floorcast.domain import State

    events = list(trace())
    kind = "exited" if corruption in ("floor", "ride") else "boarded"
    i = next(i for i, e in enumerate(events) if e.kind == kind)
    event = events[i]
    events[i] = replace(
        event,
        **{
            "car": {"car_id": "E44"},
            "floor": {"car": replace(event.car, floor=1)},
            "wait": {"wait_ms": -9},
            "ride": {"ride_ms": None},
            "door": {"car": replace(event.car, state=State.CLOSED)},
        }[corruption],
    )
    with pytest.raises(ValueError, match="Passenger balance"):
        report(tuple(events))

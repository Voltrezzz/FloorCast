import pytest

from floorcast.benchmarks import Manifest, run, trial
from floorcast.config import Building, Demand, Elevator, Scenario
from floorcast.domain import Request
from floorcast.maintenance import Withdraw
from floorcast.simulation import Simulation


def scenario(engine="legacy"):
    return Scenario(
        building=Building(
            engine=engine,
            cars=(
                Elevator(capacity=2, rated_kg=100),
                Elevator(capacity=3, rated_kg=300, start=2),
            ),
        ),
        demand=Demand(mode="automatic", minutes=5, trips_per_person_hour=2),
    )


@pytest.mark.parametrize("policy", ["nearest", "collective", "look", "scan"])
def test_benchmark_respects_explicit_party_mass(policy):
    spec = Manifest(scenario=scenario())
    trip = Request("load", 0, 2, 1, 0, load_kg=180)
    result = trial(spec, 17, policy, (trip,), None, None)
    assert result["calls"][0]["car"] == "E2"


@pytest.mark.parametrize("engine", ["legacy", "collective"])
def test_report_identifies_changed_fleet_settings_and_replays(engine):
    spec = Manifest(
        version=4,
        scenario=scenario(engine),
        seeds=(17, 42),
        policies=(
            "collective",
            "fcfs",
            "nearest",
            "directional",
            "group",
            "look",
            "scan",
            "fixed",
            "horizon",
        ),
        withdrawal=Withdraw(car_id="E1", start_ms=30000, end_ms=90000, reason="Test"),
    )
    study = run(spec)
    assert study == run(Manifest.model_validate_json(spec.model_dump_json()))
    for seed in spec.seeds:
        rows = [r for r in study["runs"] + study["healthy"] if r["seed"] == seed]
        assert len({r["traffic"] for r in rows}) == 1
        assert rows[-1]["effective"] == rows[-2]["effective"]
        for r in rows:
            assert (
                r["metrics"]["served"] + r["metrics"]["unserved_people"]
                == r["metrics"]["arrived"]
            )
    changed = {c["policy"]: set(c["changed"]) for c in study["comparisons"]}
    assert (
        changed["horizon"]
        == changed["fixed"]
        == ({"parking"} if engine == "collective" else {"engine", "parking"})
    )
    assert (
        changed["nearest"]
        == changed["fcfs"]
        == changed["directional"]
        == {"dispatch", "engine"}
    )
    assert changed["look"] == {"dispatch"}
    assert changed["scan"] == {"dispatch", "sweep_to_terminal"}
    assert changed["group"] == ({"engine"} if engine == "legacy" else set())
    previous = run(spec.model_copy(update={"version": 3}))
    for old, new in zip(previous["runs"], study["runs"], strict=True):
        assert "effective" not in old
        assert old["events"] == new["events"] and old["metrics"] == new["metrics"]


@pytest.mark.parametrize("policy", ["group", "directional", "nearest", "fcfs"])
def test_split_residual_has_one_owner_after_withdrawal(policy):
    building = scenario("collective").building.model_copy(update={"policy": policy})
    sim = Simulation(building=building)
    sim.request("party", 0, 2, count=3, load_kg=225)
    sim.maintain(Withdraw(car_id="E2", start_ms=2000, reason="Inspection"))
    events = sim.advance_until_idle(120_000)
    owner = None
    boarded = delivered = 0
    for event in events:
        if event.request_id != "party":
            continue
        if event.kind == "assigned":
            assert owner is None
            owner = event.car_id
        if event.kind in ("boarded", "pickup_released"):
            assert owner == event.car_id
            owner = None
            if event.kind == "boarded":
                assert event.car_id == "E1" and event.count == 1
                boarded += event.count
        if event.kind == "exited":
            delivered += event.count
    assert any(e.kind == "pickup_released" for e in events)
    assert owner is None and boarded == delivered == 3 and not sim.pending


@pytest.mark.parametrize("policy", ["group", "directional", "nearest", "fcfs"])
def test_aged_pickup_held_for_only_eligible_car(policy):
    building = Building(
        engine="collective",
        policy=policy,
        cars=(
            Elevator(capacity=1, floor_ms=15000, group="staff", roles=("staff",)),
            Elevator(capacity=2, roles=("passenger",)),
        ),
        open_ms=10000,
        dwell_ms=10000,
        close_ms=10000,
    )
    sim = Simulation(building=building)
    sim.request("busy", 0, 2, role="staff")
    sim.request("old", 0, 1, at_ms=1, role="staff")
    sim.request("public", 0, 1, at_ms=1)
    sim.request("new", 2, 0, at_ms=62000, role="staff", urgent=True)
    events = sim.advance_until_idle(500000)
    assignments = [(e.request_id, e.car_id) for e in events if e.kind == "assigned"]
    assert assignments == [
        ("busy", "E1"),
        ("public", "E2"),
        ("old", "E1"),
        ("new", "E1"),
    ]
    assert sum(e.count for e in events if e.kind == "exited") == 4
    assert not sim.pending

import pytest

from floorcast.benchmark_metrics import compare
from floorcast.benchmarks import Manifest, run, trial
from floorcast.config import Building, Demand, Elevator, Scenario
from floorcast.domain import Request
from floorcast.maintenance import Withdraw


def test_partial_rejection_does_not_improve_starvation():
    def sample(missing):
        return {
            "traffic": "same",
            "seed": 1,
            "calls": [
                {"id": "p", "count": 3, "unserved": True, "unserved_people": missing}
            ],
            "metrics": {
                "starvation": 3 - missing,
                "unserved_people": missing,
                "window_throughput": 1,
                "occupied_floors": 2,
                "journey_ms": 5000,
                "worst_origin_ms": 2000,
            },
        }

    result = compare([sample(1)], [sample(2)])
    assert result["starvation"]["pairs"] == 0
    assert result["journey_ms"]["pairs"] == result["worst_origin_ms"]["pairs"] == 0
    assert result["unserved_people"]["delta"] == 1
    assert compare([sample(1)], [sample(1)])["starvation"]["pairs"] == 1


def scenario():
    return Scenario(
        building=Building(
            engine="collective", cars=(Elevator(capacity=2, rated_kg=100),)
        ),
        demand=Demand(mode="automatic", minutes=5, trips_per_person_hour=1),
    )


@pytest.mark.parametrize("policy", ["collective", "fcfs"])
def test_cutoff_counts_boarding_at_boundary_and_excludes_warmup(policy):
    spec = Manifest(version=5, scenario=scenario(), train_minutes=1)
    calls = (
        Request("warm", 0, 2, 1, 59999, load_kg=75),
        Request("first", 2, 0, 1, 299000, load_kg=75),
        Request("second", 2, 0, 1, 299001, load_kg=75),
    )
    result = trial(spec, 17, policy, calls, None, None)
    m = result["metrics"]
    assert m["arrived"] == m["served"] == 2
    assert m["window_throughput"] == 0
    assert m["onboard_at_cutoff"] == m["waiting_at_cutoff"] == 1
    assert m["unresolved_at_cutoff"] == 2
    assert m["occupied_floors"] == 6 and m["empty_floors"] == 2
    assert m["worst_origin_ms"] == m["wait_ms"]
    assert m["journey_ms"] == m["wait_ms"] + m["ride_ms"]


def test_split_remainder_rejected_before_cutoff_is_resolved():
    spec = Manifest(version=5, scenario=scenario())
    call = Request("split", 0, 2, 2, 298000, load_kg=150)
    withdrawal = Withdraw(car_id="E1", start_ms=299500, reason="test")
    m = trial(spec, 17, "collective", (call,), withdrawal, None)["metrics"]
    assert m["served"] == m["unserved_people"] == 1
    assert m["onboard_at_cutoff"] == m["unresolved_at_cutoff"] == 1
    assert m["waiting_at_cutoff"] == 0
    assert m["worst_origin_ms"] == 1000


def test_v5_replay_and_v4_report_compatibility():
    spec = Manifest(
        version=5, scenario=scenario(), seeds=(11, 12), policies=("collective", "fcfs")
    )
    data = run(spec)
    assert data == run(Manifest.model_validate(data["manifest"]))
    old = run(spec.model_copy(update={"version": 4}))
    for a, b in zip(old["runs"], data["runs"], strict=True):
        assert a["events"] == b["events"] and a["traffic"] == b["traffic"]
        assert "occupied_floors" not in a["metrics"]
        assert a["metrics"].items() <= b["metrics"].items()
        assert b["metrics"]["occupied_floors"] + b["metrics"]["empty_floors"] == sum(
            car["travel_floors"] for car in b["cars"].values()
        )
    assert "journey_ms" not in old["comparisons"][0]
    for key in (
        "forecast_mae",
        "forecast_rmse",
        "occupied_floors",
        "journey_ms",
        "worst_origin_ms",
    ):
        assert data["comparisons"][0][key]["pairs"] == 2


@pytest.mark.parametrize("at", [300000, 300001])
def test_v5_rejects_arrivals_outside_demand_window(at):
    spec = Manifest(version=5, scenario=scenario())
    with pytest.raises(ValueError, match="demand window"):
        trial(spec, 17, "collective", (Request("late", 0, 2, 1, at),), None, None)


def test_compact_report_uses_collective_and_checks_accounting():
    from scripts.validate_research import compact_study

    data = run(
        Manifest(
            version=5,
            scenario=scenario(),
            seeds=(17, 42),
            policies=("nearest", "collective"),
        )
    )
    compact = compact_study(data)
    rows = compact["policies"]
    assert rows["collective"]["minus_collective"] is None
    assert rows["nearest"]["minus_collective"]["wait_ms"]["delta"] == pytest.approx(
        -data["comparisons"][0]["wait_ms"]["delta"]
    )
    data["runs"][0]["metrics"]["waiting_at_cutoff"] += 1
    with pytest.raises(ValueError, match="totals"):
        compact_study(data)


def test_old_starvation_contrast_is_retained_for_replay_only():
    spec = Manifest(
        version=4,
        scenario=scenario(),
        policies=("nearest", "collective"),
        seeds=(17,),
        withdrawal=Withdraw(car_id="E1", reason="inspection"),
    )
    old = run(spec)
    current = run(spec.model_copy(update={"version": 5}))
    assert old["maintenance_effect"]["starvation"]["pairs"] == 1
    assert current["maintenance_effect"]["starvation"]["pairs"] == 0
    assert current["maintenance_effect"]["unserved_people"]["delta"] > 0
    assert current["maintenance_effect"]["journey_ms"]["delta"] is None


@pytest.mark.parametrize(
    "change", ["missing", "policy", "traffic", "seed", "effect", "extra"]
)
def test_compact_rejects_unverified_withdrawal_contrasts(change):
    from scripts.validate_research import compact_study

    data = run(
        Manifest(
            version=5,
            scenario=scenario(),
            policies=("collective", "nearest"),
            seeds=(17, 42),
            withdrawal=Withdraw(car_id="E1", reason="inspection"),
        )
    )
    assert compact_study(data)["maintenance_effect"] == data["maintenance_effect"]
    if change == "missing":
        data["healthy"].pop()
    elif change == "effect":
        data["maintenance_effect"]["unserved_people"]["delta"] = -999
    elif change == "extra":
        data["runs"].append(dict(data["runs"][0], policy="undeclared"))
    else:
        data["healthy"][0][change] = {
            "policy": "collective",
            "traffic": "other",
            "seed": 42,
        }[change]
    with pytest.raises(ValueError):
        compact_study(data)

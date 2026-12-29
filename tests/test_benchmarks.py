import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from floorcast.api import create_app
from floorcast.benchmark_metrics import compare, interval
from floorcast.benchmarks import Manifest, run
from floorcast.maintenance import Withdraw
from floorcast.profiles import preset


def test_manifest_roundtrip_replays_identical_events(tmp_path):
    spec = Manifest(
        scenario=preset("hospital"), seeds=(17, 42), policies=("nearest", "adaptive")
    )
    file = tmp_path / "study.json"
    file.write_text(spec.model_dump_json())
    first = run(spec)
    assert first == run(Manifest.model_validate_json(file.read_text()))
    for seed in spec.seeds:
        a, b = [r for r in first["runs"] if r["seed"] == seed]
        assert a["traffic"] == b["traffic"]
        for r in (a, b):
            m = r["metrics"]
            assert m["arrived"] == m["served"] + m["unserved_people"]
    assert first["comparisons"][0]["wait_ms"]["pairs"] == 2


def test_intervals_and_pair_integrity():
    assert interval([1, 3])["ci95"] == pytest.approx([-10.7062, 14.7062])
    assert interval([])["delta"] is None
    assert interval([1])["ci95"] is None
    with pytest.raises(ValueError, match="Unpaired"):
        compare([{"seed": 1, "traffic": "x"}], [{"seed": 1, "traffic": "y"}])


@pytest.mark.parametrize(
    "params",
    [
        {"seeds": [3, 3]},
        {"policies": ["group", "group"]},
        {"train_minutes": 20, "validation_minutes": 10},
        {"seeds": [True]},
    ],
)
def test_invalid_manifest(params):
    with pytest.raises(ValidationError):
        Manifest(scenario=preset("office"), **params)


def test_empty_and_unavailable():
    s = preset("custom")
    spec = Manifest(
        scenario=s,
        seeds=(1,),
        policies=("nearest", "group"),
        withdrawal=Withdraw(car_id="E1", reason="Service"),
    )
    result = run(spec)
    m = result["runs"][0]["metrics"]
    assert m["unserved_people"] == m["arrived"] > 0 and m["wait_ms"] is None
    assert result["maintenance_effect"]["wait_ms"]["pairs"] == 0
    assert result["maintenance_effect"]["unserved_people"]["delta"] > 0
    empty = s.model_copy(
        update={"demand": s.demand.model_copy(update={"trips_per_person_hour": 0.0})}
    )
    assert (
        run(Manifest(scenario=empty, seeds=(1,)))["runs"][0]["metrics"]["arrived"] == 0
    )


def test_sensor_and_maintenance_pairs():
    spec = Manifest(
        scenario=preset("hospital"),
        seeds=(1,),
        policies=("adaptive", "congestion"),
        train_minutes=5,
        validation_minutes=5,
        withdrawal=Withdraw(
            car_id="E1", reason="Service", start_ms=700000, end_ms=1200000
        ),
    )
    data = run(spec)
    assert data["maintenance_effect"]["empty_floors"]["pairs"] == 1
    for r in data["runs"]:
        assert r["metrics"]["sensor_samples"] > 0
        assert r["metrics"]["downtime_ms"] > 0
        assert r["metrics"]["forecast_minutes"] == 20
        assert all(c["time_ms"] >= 600000 for c in r["calls"])
        assert r["traffic"] == data["healthy"][0]["traffic"]
        assert all(0 <= car["utilization"] <= 1 for car in r["cars"].values())


def test_reports_restore_isolation_and_export(tmp_path):
    db = tmp_path / "history.db"
    path = "/api/experiments"
    body = Manifest(version=5, scenario=preset("hospital"), seeds=(4,)).model_dump(
        mode="json"
    )
    with TestClient(create_app(database=db)) as client:
        assert client.post(path, json=body).status_code == 403
        client.get("/api/view")
        cookie = client.cookies["floorcast"]
        assert (
            client.post(
                path, json=body, headers={"origin": "https://other.test"}
            ).status_code
            == 403
        )
        response = client.post(path, json=body)
        assert response.status_code == 201
        saved = response.json()
        url = f"{path}/{saved['id']}"
    with TestClient(create_app(database=db)) as client:
        client.get("/api/view")
        assert client.get(url).status_code == 404 and client.get(path).json() == []
        client.cookies.clear()
        client.cookies.set("floorcast", cookie)
        assert client.get(path).json()[0]["id"] == saved["id"]
        assert client.get(url).json()["runs"] == saved["runs"]
        assert client.get(url + "?format=csv").text.startswith(
            "seed,policy,withdrawal,dispatch,engine,sweep_to_terminal,parking,sensors,lobby"
        )
        assert "occupied_floors" in client.get(url + "?format=csv").text.splitlines()[0]
        body["seeds"] = list(range(10))
        body["policies"].append("fixed")
        assert client.post(path, json=body).status_code == 422


def test_all_strategies_keep_run_timing_and_decisions_aligned():
    spec = Manifest(
        scenario=preset("office"),
        seeds=(17, 42),
        policies=(
            "nearest",
            "directional",
            "group",
            "lobby",
            "immediate",
            "fixed",
            "adaptive",
            "congestion",
        ),
        withdrawal=Withdraw(
            car_id="E2", reason="Service", start_ms=500000, end_ms=900000
        ),
    )
    timing = []
    result = run(spec, timing)
    for r, clock in zip(result["runs"] + result["healthy"], timing, strict=True):
        assert (clock["seed"], clock["policy"]) == (r["seed"], r["policy"])
        assert all(c["reason"] for c in r["calls"])
        assert r["minutes"][0]["rate"] is None
        assert r["metrics"]["sensor_samples"] > 0
    assert all(t["maintenance"] for t in timing[:-2])
    assert not any(t["maintenance"] for t in timing[-2:])
    assert any("idle" in d["reason"] for r in result["runs"] for d in r["parking"])


def test_unseen_future_does_not_change_first_forecast():
    scenario = preset("hospital")
    study = run(
        Manifest(scenario=scenario, seeds=(11, 32), policies=("group", "fixed"))
    )
    a, b, c, d = study["runs"]
    assert a["traffic"] != c["traffic"]
    assert a["minutes"][0]["rate"] == c["minutes"][0]["rate"]
    assert a["minutes"] == b["minutes"] and c["minutes"] == d["minutes"]


def test_weighted_wait_and_busy_intervals_from_known_trip():
    from floorcast.benchmark_metrics import summarize
    from floorcast.config import Building
    from floorcast.domain import Request
    from floorcast.simulation import Simulation

    building = Building(capacity=2)
    sim = Simulation(building=building)
    sim.request("trip", 0, 2, count=2)
    events = sim.advance(10000)
    result = summarize(building, (Request("trip", 0, 2, 2, 0),), events, 0, 10000, 1000)
    m = result["metrics"]
    assert m["wait_ms"] == m["median_ms"] == m["p95_ms"] == 1000
    assert m["ride_ms"] == 7000 and m["journey_ms"] == 8000
    assert m["starvation"] == 2 and m["stops"] == 2 and m["empty_floors"] == 0
    assert result["peak_queue"] == {"0": 2}
    assert result["cars"]["E1"]["utilization"] == 1
    assert result["cars"]["E1"]["rider_utilization"] == 0.7

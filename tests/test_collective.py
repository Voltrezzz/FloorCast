from floorcast.config import Building, Elevator, Floor
from floorcast.simulation import Simulation


def building(**options):
    return Building(
        engine="collective",
        cars=(Elevator(capacity=3, rated_kg=250),),
        floors=tuple(Floor(number=n, purpose="Public") for n in range(4)),
        **options,
    )


def crossing():
    sim = Simulation(building=building())
    sim.request("first", 0, 3, count=2)
    sim.request("second", 1, 2, count=2, at_ms=500)
    events = sim.advance_until_idle(120_000)
    assert sim.pending == 0
    assert events[-1].kind == "idle"
    return events


def test_intermediate_pickup_and_split_party_replay():
    events = crossing()
    transfers = [
        (e.kind, e.request_id, e.count, e.car.floor, e.car.occupancy)
        for e in events
        if e.kind in {"boarded", "exited"}
    ]
    assert transfers == [
        ("boarded", "first", 2, 0, 2),
        ("boarded", "second", 1, 1, 3),
        ("exited", "second", 1, 2, 2),
        ("exited", "first", 2, 3, 0),
        ("boarded", "second", 1, 1, 1),
        ("exited", "second", 1, 2, 0),
    ]
    assert events == crossing()


def test_withdrawal_finishes_onboard_service_without_new_boarding():
    from floorcast.maintenance import Withdraw

    sim = Simulation(building=building())
    sim.request("onboard", 0, 3, count=2)
    sim.request("waiting", 1, 2, at_ms=1500)
    sim.maintain(Withdraw(car_id="E1", reason="Test", start_ms=2000))
    events = sim.advance_until_idle(120_000)
    assert [
        (e.kind, e.request_id, e.count)
        for e in events
        if e.kind in {"exited", "unserved"}
    ] == [
        ("unserved", "waiting", 1),
        ("exited", "onboard", 2),
    ]
    offline = next(e for e in events if e.kind == "maintenance_started")
    assert offline.car.occupancy == 0
    assert sim.pending == 0


def test_shared_checkpoint_replays_active_split(tmp_path):
    from floorcast.config import Demand, Scenario
    from floorcast.storage import Archive
    from floorcast.viewer import Viewer

    path = tmp_path / "shared.db"
    archive = Archive(path)
    run = Viewer(0)
    run.configure(
        0,
        Scenario(
            building=building(), demand=Demand(mode="hybrid", trips_per_person_hour=0.0)
        ),
    )
    run.add(0, 3, 2)
    run.add(1, 2, 2)
    run.advance_to(8_000)
    archive.save("test", run, new=True)
    archive.close()
    archive = Archive(path)
    try:
        restored = archive.restore("test", 0)
        assert restored is not None
        assert restored.snapshot() == run.snapshot()
        restored.advance_to(120_000)
        run.advance_to(120_000)
        assert restored.uncommitted == run.uncommitted
        assert restored.served == run.served == 4
    finally:
        archive.close()


def test_summary_weights_each_portion():
    from floorcast.benchmark_metrics import summarize
    from floorcast.domain import Request

    events = crossing()
    result = summarize(
        building(),
        (Request("first", 0, 3, 2, 0), Request("second", 1, 2, 2, 500)),
        events,
        0,
        events[-1].time_ms,
        60_000,
    )
    assert result["metrics"]["served"] == 4
    second = result["calls"][1]
    assert len(second["portions"]) == 2
    assert sum(p["count"] for p in second["portions"]) == 2
    assert second["portions"][0]["wait_ms"] < second["portions"][1]["wait_ms"]


def test_sensor_reads_total_cabin_mass():
    import json

    from floorcast.config import Sensors

    sim = Simulation(building=building(), sensors=Sensors(enabled=True, noise_kg=0.0))
    sim.request("first", 0, 3, load_kg=100)
    sim.request("second", 0, 1, load_kg=60)
    packets = [
        json.loads(e.reason)
        for e in sim.advance_until_idle(120_000)
        if e.kind == "sensor_sample"
    ]
    assert [p["reading"]["kg"] for p in packets if "reading" in p] == [
        100,
        160,
        100,
        0,
    ]


def test_horizon_outlook_holds_without_evidence_and_prices_relocation():
    from floorcast.config import Parking
    from floorcast.learning import FloorEstimate, Forecast
    from floorcast.parking import Position, choose_horizon

    car = Position("E1", 0, 2000, (0, 1, 2), "passenger")
    settings = Parking(policy="horizon")
    assert choose_horizon(settings, car, (car,), (), None).target is None
    peak = Forecast("ready", False, 10.0, 1.0, (FloorEstimate(2, 0.95, 0.02),))
    assert choose_horizon(settings, car, (car,), (peak,) * 15, None).target == 2
    covered = Position("E2", 2, 2000, (0, 1, 2), "passenger")
    assert (
        choose_horizon(settings, car, (car, covered), (peak,) * 15, None).target is None
    )


def test_horizon_projection_does_not_consume_future_minutes():
    from datetime import datetime

    from floorcast.config import Learning
    from floorcast.forecast import MINUTE_MS, LiveForecast

    forecast = LiveForecast(building().floors, Learning(), datetime(2026, 2, 11, 7, 30))
    for minute in range(30):
        for _ in range(6):
            forecast.call(minute * MINUTE_MS, 0)
    forecast.advance(30 * MINUTE_MS)
    checkpoint = forecast.checkpoint()
    bins = forecast.parking_outlook()
    assert len(bins) == 15 and all(not estimate.fallback for estimate in bins)
    assert forecast.checkpoint() == checkpoint

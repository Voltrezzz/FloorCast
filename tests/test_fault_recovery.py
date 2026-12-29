"""Combined maintenance, telemetry and observation coverage regressions."""

import json
import os
import secrets

import pytest

from floorcast.config import Building, Demand, Elevator, Parking, Scenario, Sensors
from floorcast.maintenance import Coverage, Diagnostic, Restore, Withdraw
from floorcast.simulation import Simulation
from floorcast.storage import Archive
from floorcast.viewer import Viewer


@pytest.mark.parametrize("hosted", [False, True])
def test_restart_during_shared_drain_with_delayed_packets_and_two_outages(
    tmp_path, hosted
):
    database = (
        os.getenv("FLOORCAST_TEST_POSTGRES") if hosted else tmp_path / "shared.db"
    )
    if not database:
        pytest.skip("Requires a dedicated PostgreSQL test database")
    key = secrets.token_urlsafe()
    live = Viewer(0)
    live.configure(
        0,
        Scenario(
            building=Building(engine="collective", cars=(Elevator(capacity=3),)),
            demand=Demand(mode="hybrid", trips_per_person_hour=0),
            sensors=Sensors(enabled=True, delay_ms=2500, miss=0, false_positive=0),
        ),
    )
    live.add(0, 2, 2, load_kg=150)
    live.add(0, 1, 1, load_kg=75)
    live.advance_to(1200)
    assert live.sim.car.occupancy == 3 and live.sim.sensor_pending
    live.maintain(Coverage(online=False))
    for signal, value in [("sensor_link", 0), ("heartbeat", 6000)]:
        live.maintain(Diagnostic(car_id="E1", signal=signal, reading=value))
    live.maintain(Withdraw(car_id="E1", reason="Confirmed", confirm_fault=True))
    assert live.sim.maintenance_status("E1")["status"] == "draining"
    archive = Archive(database)
    try:
        archive.save(key, live, new=True)
    finally:
        archive.close()
    archive = Archive(database)
    try:
        recovered = archive.restore(key, 0)
        assert live.snapshot() == recovered.snapshot()
        for run in (live, recovered):
            run.advance_to(3500)
            assert not run.sim.sensors.ready("E1")
            run.add(1, 2)
            run.advance_to(20000)
            assert run.served == 3 and run.unserved == 1
            assert run.sim.car.occupancy == 0 and not run.sim.car.available
            assert run.sim.sensors.cabins["E1"]["estimate"]["riders"] is None
            run.maintain(Diagnostic(car_id="E1", signal="heartbeat", reading=0))
            with pytest.raises(ValueError, match="Clear"):
                run.maintain(Restore(car_id="E1"))
            run.maintain(Diagnostic(car_id="E1", signal="sensor_link", reading=1))
            run.maintain(Restore(car_id="E1"))
            run.advance_to(22499)
            assert not run.sim.sensors.ready("E1")
            run.advance_to(22500)
            assert run.sim.sensors.ready("E1")
            run.advance_to(60000)
            run.maintain(Coverage(online=True))
            run.add(0, 1)
            run.advance_to(120000)
            assert run.served == 4 and run.forecast.censored_minutes == 1
            assert run.forecast.model.calls == run.forecast.model.exposure == 1
            assert run.forecast.boardings == 0
        assert recovered.uncommitted == live.uncommitted
        assert recovered.snapshot() == live.snapshot()
        archive.save(key, recovered)
        assert archive.restore(key, 0).snapshot() == live.snapshot()
    finally:
        archive.close()


def test_delayed_packet_cannot_reactivate_link_or_expose_position_to_dispatch():
    sim = Simulation(
        building=Building(engine="collective", cars=(Elevator(start=2), Elevator())),
        sensors=Sensors(enabled=True, delay_ms=500),
    )
    sim.maintain(Diagnostic(car_id="E1", signal="sensor_link", reading=0))
    sim.advance(500)
    assert not sim.sensors.ready("E1") and sim.sensors.ready("E2")
    with pytest.raises(ValueError, match="Missing current position"):
        sim.sensors.position("E1")
    sim.request("pick", 0, 1)
    events = sim.advance_until_idle(30000)
    assignment = next(e for e in events if e.kind == "assigned")
    assert assignment.car_id == "E1" and "Telemetry unavailable" in assignment.reason
    packets = [
        json.loads(e.reason)
        for e in events
        if e.kind == "sensor_sample" and e.car_id == "E1"
    ]
    assert packets and all(p["telemetry"]["floor"] is None for p in packets)
    assert sum(e.count for e in events if e.kind == "exited") == 1


def test_withdrawal_during_empty_segment_with_delayed_telemetry():
    sim = Simulation(
        building=Building(engine="collective", cars=(Elevator(start=2),)),
        sensors=Sensors(enabled=True, delay_ms=500),
        parking=Parking(policy="lobby", idle_seconds=1),
    )
    sim.maintain(Withdraw(car_id="E1", start_ms=1500, reason="Inspection"))
    events = sim.advance_until_idle(10000)
    assert [(e.kind, e.time_ms) for e in events if e.kind.startswith("parking_")] == [
        ("parking_started", 1000),
        ("parking_departed", 1000),
        ("parking_cancelled", 1500),
        ("parking_landed", 3000),
    ]
    assert not sim.car.available and sim.car.floor == 1 and not sim.sensor_pending
    assert sim.sensors.position("E1") == 1


@pytest.mark.parametrize("outage", [0, 1])
def test_shared_observation_audit_excludes_missing_samples(outage):
    from scripts.audit_sensors import audit

    settings = Sensors(
        enabled=True,
        delay_ms=2500,
        outage=outage,
        noise_kg=0,
        miss=0,
        reverse=0,
        false_positive=0,
    )
    report = audit(settings, cycles=2)
    assert report == audit(settings, cycles=2)
    assert report["served"] == 10
    for channel, row in report["scores"].items():
        assert row["samples"] == 12
        if outage:
            assert row["available"] == 0 and row["mae"] is None
        else:
            assert row["available"] == 12
            if channel != "weight":
                assert row["mae"] == 0

import json

import pytest

from floorcast.config import Building, Demand, Elevator, Parking, Scenario, Sensors
from floorcast.sensors import Fusion, Instruments, Reading
from floorcast.simulation import Simulation
from floorcast.storage import Archive
from floorcast.viewer import Viewer


def test_bidirectional_counter_and_missed_crossings():
    settings = Sensors(enabled=True, miss=0, reverse=0, false_positive=0, outage=0)
    meter = Instruments(settings)
    fusion = Fusion(6, settings)
    for entering, leaving, expected in [(4, 0, 4), (1, 3, 2), (0, 2, 0)]:
        sample = meter.cabin(entering, leaving, expected, None)
        assert (sample.entered, sample.exited) == (entering, leaving)
        assert fusion.update(sample).counter == expected
    broken = Instruments(Sensors(enabled=True, miss=1, false_positive=0))
    assert broken.cabin(3, 0, 3, None).entered == 0


@pytest.mark.parametrize(
    "patch,expected",
    [
        ({"reverse": 1}, (0, 3)),
        ({"miss": 1}, (0, 0)),
        ({"false_positive": 1}, (4, 1)),
        ({"outage": 1}, (None, None)),
        ({"counter": False}, (None, None)),
    ],
)
def test_channel_corruption(patch, expected):
    s = Sensors(
        **{"enabled": True, "miss": 0, "reverse": 0, "false_positive": 0, **patch}
    )
    r = Instruments(s).cabin(3, 0, 3, 200)
    assert (r.entered, r.exited) == expected
    if s.outage:
        assert r.depth is None and r.kg is None


def test_confidence_and_reconciliation():
    f = Fusion(6, Sensors())
    stable = f.update(Reading(2, 0, 2, 150))
    conflict = f.update(Reading(4, 0, 1, 75))
    assert stable.riders == 2 and stable.confidence > conflict.confidence
    reset = f.update(Reading(0, 1, 0, 2))
    assert reset.reconciled and reset.counter > 0 and reset.riders == 0
    gap = f.update(Reading(None, None, None, None))
    assert gap.confidence == 0 and gap.riders is None
    assert f.update(Reading(2, 0, None, None)).riders is None
    assert f.update(Reading(None, None, 2, 150)).riders == 2


def test_seeded_noise_and_independent_channels_are_bounded():
    cfg = Sensors(enabled=True, noise_kg=100, seed=218)
    a, b, c = (
        Instruments(cfg),
        Instruments(cfg.model_copy(update={"counter": False})),
        Instruments(cfg),
    )
    f = Fusion(4, cfg)
    masses = set()
    for _ in range(100):
        r = a.cabin(4, 0, 4, 300)
        assert r == c.cabin(4, 0, 4, 300)
        assert r.kg == b.cabin(4, 0, 4, 300).kg
        masses.add(r.kg)
        e = f.update(r)
        assert 0 <= e.riders <= 4 and 0 <= e.confidence <= 1
    assert len(masses) > 80


def test_missing_telemetry_preserves_eligibility_and_blocks_parking():
    sim = Simulation(
        building=Building(cars=(Elevator(start=2), Elevator(start=1))),
        sensors=Sensors(enabled=True, outage=1),
        parking=Parking(policy="lobby", idle_seconds=1),
    )
    sim.request("a", 1, 0)
    events = sim.advance_until_idle(50_000)
    assert [e.car_id for e in events if e.kind == "assigned"] == ["E1"]
    assert any(
        e.kind == "assigned" and "Telemetry unavailable" in e.reason for e in events
    )
    assert sum(e.kind == "exited" for e in events) == 1 and sim.pending == 0
    assert not any(e.kind == "parking_started" for e in events)
    assert sim.sensors.queues[1]["waiting"] is None
    assert sim.sensors.cabins["E1"]["estimate"]["riders"] is None


def test_delayed_floor_queue_is_people_and_delayed_packets_drain():
    sim = Simulation(
        building=Building(capacity=5),
        sensors=Sensors(enabled=True, delay_ms=500, miss=0, false_positive=0),
    )
    sim.request("party", 0, 1, count=4)
    sim.advance(499)
    assert not sim.sensors.queues
    sim.advance(500)
    assert sim.sensors.queues[0]["waiting"] == 4
    sim.advance(1499)
    assert sim.sensors.queues[0]["waiting"] == 4
    assert "reading" not in sim.sensors.cabins["E1"]
    sim.advance(1500)
    assert sim.sensors.queues[0]["waiting"] == 0
    sim.advance_until_idle(9000)
    assert sim.now == 8500 and not sim.sensor_pending
    assert sim.sensors.cabins["E1"]["reading"]["exited"] == 4


def test_cargo_affects_safety_and_explicit_mass_includes_cargo():
    sim = Simulation(
        building=Building(cars=(Elevator(rated_kg=100),)),
        sensors=Sensors(enabled=True, cargo_kg=100, noise_kg=0),
    )
    sim.request("too_heavy", 0, 1)
    sim.request("given", 0, 1, load_kg=90)
    trace = sim.advance(1000)
    assert [e.request_id for e in trace if e.kind == "unserved"] == ["too_heavy"]
    assert sim.sensors.cabins["E1"]["reading"]["kg"] == 90


def test_measurements_replay_and_archive_are_causal(tmp_path):
    archive = Archive(tmp_path / "test.db")
    v = Viewer(0)
    scenario = Scenario(
        sensors=Sensors(enabled=True, delay_ms=2500, outage=0.15),
        building=Building(cars=(Elevator(), Elevator(start=1))),
        demand=Demand(mode="automatic", minutes=10, trips_per_person_hour=2),
    )
    v.configure(0, scenario)
    v.advance_to(1500)
    assert all(
        not row.get("telemetry") for row in v.snapshot()["sensors"]["cabins"].values()
    )
    archive.save("session", v, new=True)
    restored = archive.restore("session", 0)
    for ms in range(2000, 650001, 1000):
        restored.advance_to(ms)
    v.advance_to(650000)
    assert v.snapshot() == restored.snapshot() and v.uncommitted == restored.uncommitted
    assert v.served > 0 and v.forecast.boardings == 0 and v.forecast.model.calls > 0
    archive.save("session", restored)
    rows = archive.run_events("session", restored.run_id, source="sensor")
    assert rows and all(
        r["family"] == "sensor" and r["request_ref"] is None for r in rows
    )
    assert all(
        json.loads(r["reason"])["sample_ms"] + 2500 == r["time_ms"] for r in rows
    )
    assert archive.restore("session", 0).snapshot() == v.snapshot()
    archive.close()


@pytest.mark.parametrize(
    ("lobby", "urgent", "expected"),
    [(True, False, "crowded"), (False, False, "first"), (True, True, "first")],
)
def test_group_uses_only_delivered_queues_for_normal_ties(lobby, urgent, expected):
    sim = Simulation(
        building=Building(cars=(Elevator(capacity=5),)),
        sensors=Sensors(enabled=True, miss=0, false_positive=0, lobby=lobby),
    )
    sim.request("first", 0, 1, urgent=urgent)
    sim.request("crowded", 2, 0, count=4)
    trace = sim.advance(0)
    assert [e.request_id for e in trace if e.kind == "assigned"] == [expected]


def test_operator_link_failure_masks_instruments_until_reconnection():
    from floorcast.maintenance import Diagnostic

    sim = Simulation(sensors=Sensors(enabled=True))
    sim.maintain(Diagnostic(car_id="E1", signal="sensor_link", reading=0))
    sim.request("call", 0, 2)
    sim.advance(1000)
    assert sim.sensors.cabins["E1"]["estimate"]["riders"] is None
    assert sim.car.occupancy == 1 and not sim.sensors.ready("E1")
    sim.maintain(Diagnostic(car_id="E1", signal="sensor_link", reading=1))
    sim.advance(10000)
    assert sim.sensors.ready("E1")


def test_delayed_telemetry_interrupts_parking_at_a_safe_landing():
    sim = Simulation(
        building=Building(cars=(Elevator(start=2),)),
        sensors=Sensors(enabled=True, delay_ms=100),
        parking=Parking(policy="lobby", idle_seconds=1),
    )
    events = sim.advance_until_idle(10_000)
    assert [e.car.floor for e in events if e.kind == "parking_landed"] == [1]
    assert sim.car.floor == 1 and not sim.parking_pending
    assert any(e.kind == "parking_cancelled" for e in events)

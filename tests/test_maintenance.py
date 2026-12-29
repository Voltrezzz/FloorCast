import pytest

from floorcast.config import Building, Demand, Elevator, Learning, Parking
from floorcast.domain import State
from floorcast.forecast import LiveForecast
from floorcast.maintenance import Coverage, Diagnostic, Restore, Withdraw
from floorcast.simulation import Simulation


def test_scheduled_withdrawal_wins_tie_with_dispatch_and_parking():
    sim = Simulation(
        building=Building(cars=(Elevator(start=2), Elevator())),
        parking=Parking(policy="lobby"),
    )
    sim.maintain(
        Withdraw(car_id="E1", start_ms=180_000, end_ms=240_000, reason="Inspection")
    )
    sim.request("tie", 2, 0, at_ms=180_000)
    events = sim.advance(180_000)
    assert [e.car_id for e in events if e.kind == "assigned"] == ["E2"]
    assert not any(e.kind == "parking_departed" and e.car_id == "E1" for e in events)
    assert not sim.cars["E1"].available and sim.cars["E1"].floor == 2
    assert sim.parking_status("E1")["deadline_ms"] is None
    assert len(sim.calls) == 1
    sim.advance(240_000)
    assert sim.cars["E1"].available


@pytest.mark.parametrize("start", [0, 2])
def test_unboarded_pickup_reassigned_once_from_opening_or_moving_car(start):
    sim = Simulation(building=Building(cars=(Elevator(start=start), Elevator(start=2))))
    sim.request("one", 0, 1)
    events = list(sim.advance(0))
    sim.maintain(Withdraw(car_id="E1", reason="Inspection", start_ms=1000))
    events.extend(sim.advance_until_idle(40_000))
    assert [(e.car_id, e.request_id) for e in events if e.kind == "assigned"] == [
        ("E1", "one"),
        ("E2", "one"),
    ]
    assert [e.car_id for e in events if e.kind == "boarded"] == ["E2"]
    assert [e.car_id for e in events if e.kind == "exited"] == ["E2"]
    assert len(sim.calls) == 1 and not sim.pending
    assert not sim.cars["E1"].available and sim.cars["E1"].occupancy == 0


def test_onboard_trip_drains_even_when_scheduled_end_precedes_safe_closure():
    sim = Simulation(building=Building(cars=(Elevator(), Elevator(start=2))))
    sim.request("onboard", 0, 2)
    sim.maintain(
        Withdraw(car_id="E1", start_ms=4_000, end_ms=6_000, reason="Inspection")
    )
    sim.request("new", 0, 1, at_ms=5_000)
    events = list(sim.advance(6_000))
    assert sim.maintenance_status("E1")["status"] == "draining"
    assert sim.cars["E1"].occupancy == 1
    assert [(e.request_id, e.car_id) for e in events if e.kind == "assigned"] == [
        ("onboard", "E1"),
        ("new", "E2"),
    ]
    events.extend(sim.advance_until_idle(30_000))
    assert [(e.request_id, e.car_id) for e in events if e.kind == "exited"] == [
        ("onboard", "E1"),
        ("new", "E2"),
    ]
    assert [
        (e.kind, e.time_ms)
        for e in events
        if e.kind in ("maintenance_started", "maintenance_ended")
    ] == [("maintenance_started", 10_000), ("maintenance_ended", 10_000)]
    assert sim.cars["E1"].available and sim.cars["E1"].occupancy == 0


def test_withdrawal_during_empty_parking_ends_at_next_permitted_landing():
    sim = Simulation(
        building=Building(cars=(Elevator(start=2),)),
        parking=Parking(policy="lobby", idle_seconds=1),
    )
    sim.maintain(Withdraw(car_id="E1", start_ms=2_000, reason="Inspection"))
    events = sim.advance_until_idle(10_000)
    assert sim.now == 3_000
    assert [
        (e.time_ms, e.car.target) for e in events if e.kind == "parking_departed"
    ] == [(1_000, 1)]
    assert not sim.car.available and sim.car.floor == 1 and sim.car.state is State.IDLE
    assert not sim.parking_pending


def test_queued_ticket_is_removed_if_no_remaining_compatible_car():
    sim = Simulation(
        building=Building(cars=(Elevator(), Elevator(group="staff", roles=("staff",))))
    )
    sim.request("onboard", 0, 2)
    sim.request("queue", 0, 1, at_ms=2_000, group="passenger")
    sim.maintain(Withdraw(car_id="E1", start_ms=3_000, reason="Inspection"))
    sim.request("during", 1, 0, at_ms=5_000, group="passenger")
    events = sim.advance_until_idle(20_000)
    assert [e.request_id for e in events if e.kind == "unserved"] == ["queue", "during"]
    assert [e.request_id for e in events if e.kind == "exited"] == ["onboard"]
    assert sim.pending == 0 and len(sim.calls) == 3


def test_cancel_schedule_and_stale_end_cannot_restore_new_order():
    sim = Simulation()
    sim.maintain(Withdraw(car_id="E1", start_ms=10, end_ms=20, reason="First"))
    sim.advance(0)
    sim.maintain(Restore(car_id="E1"))
    sim.advance(0)
    sim.maintain(Withdraw(car_id="E1", start_ms=11, reason="Second"))
    events = sim.advance(30)
    assert [e.time_ms for e in events if e.kind == "maintenance_started"] == [11]
    assert not sim.car.available and sim.maintenance_status("E1")["reason"] == "Second"


@pytest.mark.parametrize(
    ("signal", "invalid", "normal"),
    [
        ("heartbeat", 5001, 5000),
        ("travel", 2001, 2000),
        ("door", 1001, 1000),
        ("floor", 26, 2),
        ("sensor_link", 0, 1),
        ("occupancy", 1.5, 1),
        ("inactivity", 10_001, 10_000),
        ("load", -1, 0),
    ],
)
def test_anomaly_detection_does_not_withdraw_and_normal_sample_clears(
    signal, invalid, normal
):
    sim = Simulation()
    sim.maintain(Diagnostic(car_id="E1", signal=signal, reading=invalid))
    assert sim.advance(0)[-1].kind == "fault_suspected"
    assert sim.car.available and signal in sim.maintenance_status("E1")["faults"]
    sim.maintain(Diagnostic(car_id="E1", signal=signal, reading=normal))
    assert sim.advance(0)[-1].kind == "fault_cleared"
    assert not sim.maintenance_status("E1")["faults"]


def test_confirmation_and_restoration_gate():
    sim = Simulation()
    order = Withdraw(car_id="E1", reason="Confirmed", confirm_fault=True)
    with pytest.raises(ValueError, match="no diagnostic"):
        sim.maintain(order)
    sim.maintain(Diagnostic(car_id="E1", signal="heartbeat", reading=6000))
    sim.advance(0)
    sim.maintain(order)
    assert [e.kind for e in sim.advance(0)] == [
        "fault_confirmed",
        "maintenance_started",
    ]
    assert sim.maintenance_status("E1")["confirmed_fault"]
    with pytest.raises(ValueError, match="Clear"):
        sim.maintain(Restore(car_id="E1"))
    sim.maintain(Diagnostic(car_id="E1", signal="heartbeat", reading=0))
    sim.advance(0)
    sim.maintain(Restore(car_id="E1"))
    sim.advance(0)
    assert sim.car.available


def test_unserved_demand_remains_observable_and_feed_gap_is_censored():
    building = Building()
    sim = Simulation(
        building=building,
        horizon_ms=360_000,
        forecast_factory=lambda: LiveForecast(
            building.floors, Learning(), Demand().start()
        ),
    )
    sim.maintain(Withdraw(car_id="E1", reason="Inspection"))
    for i, t in enumerate((1000, 61_000, 130_000, 190_000, 250_000)):
        sim.request(str(i), 0, 1, at_ms=t)
    events = list(sim.advance(70_000))
    assert sim.forecast.snapshot()["observed_calls"] == 2
    assert all(e.kind != "boarded" for e in events)
    sim.maintain(Coverage(online=False))
    events.extend(sim.advance(150_000))
    assert sim.forecast.predict().fallback
    sim.maintain(Coverage(online=True))
    events.extend(sim.advance(300_000))
    assert sum(e.kind == "unserved" for e in events) == 5
    assert len(sim.calls) == 5
    assert sim.forecast.model.exposure == 3
    assert sim.forecast.censored_minutes == 2
    assert sim.forecast.model.calls == 3
    assert sim.forecast.boardings == 0


def test_feed_changes_at_minute_boundaries_censor_only_outage_interval():
    building = Building()
    forecast = LiveForecast(building.floors, Learning(), Demand().start())
    forecast.call(59_999, 0)
    forecast.coverage(60_000, False)
    forecast.call(60_000, 1)
    forecast.coverage(120_000, True)
    forecast.call(120_000, 2)
    forecast.advance(180_000)
    assert forecast.censored_minutes == 1
    assert forecast.model.exposure == 2 and forecast.model.calls == 2


def test_plausible_occupancy_mismatch_uses_independent_reference():
    sim = Simulation()
    sim.maintain(
        Diagnostic(car_id="E1", signal="occupancy", reading=0, reference_count=1)
    )
    assert sim.advance(0)[-1].kind == "fault_suspected"
    sim.maintain(
        Diagnostic(car_id="E1", signal="occupancy", reading=1, reference_count=1)
    )
    assert sim.advance(0)[-1].kind == "fault_cleared"
    assert sim.car.occupancy == 0


def test_draining_idle_clock_processes_immediate_controls_without_future_ticks():
    sim = Simulation()
    sim.maintain(Coverage(online=False))
    sim.maintain(Diagnostic(car_id="E1", signal="heartbeat", reading=6000))
    assert [e.kind for e in sim.advance_until_idle(10000)] == [
        "hall_feed_unavailable",
        "fault_suspected",
    ]
    assert sim.now == 0 and not sim.feed_online
    sim.maintain(Withdraw(car_id="E1", reason="Inspection"))
    sim.advance_until_idle(10000)
    assert not sim.car.available
    sim.maintain(Restore(car_id="E1"))
    assert [e.kind for e in sim.advance_until_idle(0)] == ["maintenance_ended"]
    assert sim.car.available and sim.now == 0


def test_same_tick_new_diagnostic_blocks_queued_confirmed_fault_restore():
    sim = Simulation()
    sim.maintain(Diagnostic(car_id="E1", signal="heartbeat", reading=6000))
    sim.advance(0)
    sim.maintain(Withdraw(car_id="E1", reason="Confirmed", confirm_fault=True))
    sim.advance(0)
    sim.maintain(Diagnostic(car_id="E1", signal="heartbeat", reading=0))
    sim.advance(0)
    sim.maintain(Diagnostic(car_id="E1", signal="sensor_link", reading=0))
    sim.maintain(Restore(car_id="E1"))
    sim.request("blocked", 0, 1)
    events = sim.advance(0)
    assert not sim.car.available
    assert [e.kind for e in events if e.request_id] == ["arrival", "unserved"]
    assert [e.kind for e in events if e.source == "maintenance"] == [
        "fault_suspected",
        "maintenance_restore_blocked",
    ]
    sim.maintain(Diagnostic(car_id="E1", signal="sensor_link", reading=1))
    sim.advance(0)
    sim.maintain(Restore(car_id="E1"))
    sim.advance(0)
    assert sim.car.available


def test_same_tick_alert_clear_prevents_stale_fault_confirmation():
    sim = Simulation()
    sim.maintain(Diagnostic(car_id="E1", signal="heartbeat", reading=6001))
    sim.advance(0)
    sim.maintain(Diagnostic(car_id="E1", signal="heartbeat", reading=0))
    sim.maintain(Withdraw(car_id="E1", reason="Fault", confirm_fault=True))
    sim.request("ride", 0, 1)
    events = sim.advance_until_idle(20000)
    assert [e.kind for e in events if e.source == "maintenance"] == [
        "fault_cleared",
        "maintenance_cancelled",
    ]
    assert sum(e.count for e in events if e.kind == "exited") == 1
    assert sim.maintenance_status("E1")["status"] == "in_service"
    assert not sim.maintenance_pending and sim.car.available

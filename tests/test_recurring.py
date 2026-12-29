"""Synthetic checks for recurring demand and sub-one-call parking."""

from datetime import datetime, timedelta
from math import sqrt

from floorcast.config import Floor, Learning, Parking
from floorcast.learning import MINUTE, DemandModel, FloorEstimate, Forecast
from floorcast.parking import Position, choose_horizon

START = datetime(2026, 1, 5, 18)
FLOORS = tuple(Floor(number=n, purpose="Office") for n in range(10))


def recurring(settings):
    model = DemandModel(FLOORS, settings)
    tomorrow = START + timedelta(days=14)
    for minute in range(14 * 1440):
        at = START + minute * MINUTE
        counts = [0] * 10
        if at.hour == 18 and at.minute < 5:
            counts[0] = 1
            counts[5] = 10
        else:
            counts[minute % 10] = 1
        model.update(at, tuple(counts))
    return model, model.predict(tomorrow)


def test_two_weeks_of_recurring_rush_survive_until_next_rush():
    model, forecast = recurring(Learning(version="demand-v2"))
    assert forecast.floors[5].probability > 0.5
    assert forecast.status == "ready"
    assert model.shifts == 0


def parking(settings):
    car = Position("E1", 0, 2000, tuple(range(6)), "passenger")
    peak = Forecast(
        "ready",
        False,
        0.8,
        sqrt(0.8 * 1.01),
        (
            FloorEstimate(0, 0.1, 0.03),
            FloorEstimate(5, 0.9, 0.03),
        ),
    )
    return choose_horizon(settings, car, (car,), (peak,) * 15, None)


def test_moderate_demand_can_justify_moving():
    assert parking(Parking(policy="horizon", horizon_version="horizon-v2")).target == 5


def test_unversioned_scenarios_keep_the_original_behavior():
    import pytest

    model, forecast = recurring(Learning())
    assert forecast.floors[5].probability == pytest.approx(0.100438619)
    assert model.shifts == 27
    assert "version" not in Learning().model_dump()
    assert "horizon_version" not in Parking().model_dump()
    assert parking(Parking(policy="horizon")).gate == "zero_rate"


def test_only_persistent_match_changes_a_slot():
    model = DemandModel(FLOORS, Learning(version="demand-v2"))

    def observe(day, origin):
        at = START + timedelta(days=day)
        for i in range(5):
            model.update(
                at + i * MINUTE, tuple(4 if j == origin else 0 for j in range(10))
            )
        return model.predict(at + 5 * MINUTE)

    for day in range(5):
        observe(day, 5)
    # Weekend demand belongs to a separate profile.
    observe(5, 2)
    observe(6, 2)
    observe(7, 1)
    assert model.shifts == 0
    observe(8, 5)
    observe(9, 1)
    assert model.shifts == 0
    assert observe(10, 1).status == "drift"
    assert model.shifts == 1
    assert model.predict(START + timedelta(days=12)).floors[2].probability > 0.8


def test_rate_shift_requires_repetition_and_a_complete_observed_block():
    model = DemandModel(FLOORS, Learning(version="demand-v2"))
    for day in range(12):
        for i in range(5):
            counts = (0,) * 10 if day < 7 else (10,) + (0,) * 9
            model.update(
                START + timedelta(days=day, minutes=i),
                None if day == 8 and i == 2 else counts,
            )
        if day <= 9:
            assert model.shifts == 0
    assert model.shifts == 1


def test_four_week_decay_is_causal_and_applies_to_historical_origins():
    model = DemandModel(FLOORS, Learning(version="demand-v2"))
    for _ in range(20):
        model.seed(START, 5)
    before = model.parameters()
    at = START + timedelta(weeks=4)
    result = model.predict(at)
    assert result.floors[5].probability == 10.5 / 15
    assert result.calls_per_minute is None
    assert model.parameters() == before
    model.seed(at, 1)
    assert model.predict(at).floors[5].probability == 10.5 / 16


def test_new_gate_accounts_for_uncertainty_and_still_charges_for_travel():
    from math import expm1

    from floorcast.parking import arrival_chance

    assert arrival_chance(0.8, sqrt(0.8)) == -expm1(-0.8)
    assert 0 < arrival_chance(0.8, 2) < arrival_chance(0.8, 1)
    assert (
        parking(
            Parking(policy="horizon", horizon_version="horizon-v2", move_cost=1)
        ).target
        is None
    )


def test_new_versions_survive_archive_replay(tmp_path):
    from floorcast.config import Demand, Scenario
    from floorcast.storage import Archive
    from floorcast.viewer import Viewer

    scenario = Scenario(
        learning=Learning(version="demand-v2"),
        parking=Parking(policy="horizon", horizon_version="horizon-v2"),
        demand=Demand(mode="automatic", minutes=30),
    )
    viewer = Viewer(0)
    viewer.configure(0, scenario)
    archive = Archive(tmp_path / "versions.db")
    try:
        archive.save("owner", viewer, new=True)
        viewer.advance_to(355000)
        archive.save("owner", viewer)
        restored = archive.restore("owner", 0)
        assert restored.scenario == scenario
        assert restored.forecast.snapshot()["version"] == "demand-v2"
        assert restored.forecast.checkpoint() == viewer.forecast.checkpoint()
    finally:
        archive.close()


def test_live_outlook_uses_only_completed_recurring_observations():
    from floorcast.forecast import MINUTE_MS, LiveForecast

    live = LiveForecast(FLOORS[:6], Learning(version="demand-v2"), START)
    for day in range(28):
        for minute in range(15):
            if minute % 5 != 4:
                floor = 0 if day % 7 in (0, 1) and minute % 5 == 0 else 5
                live.call((day * 1440 + minute) * MINUTE_MS, floor)
    live.advance(28 * 1440 * MINUTE_MS)
    before = live.checkpoint()
    outlook = live.parking_outlook()
    assert live.checkpoint() == before
    assert len(outlook) == 15
    car = Position("E1", 0, 2000, tuple(range(6)), "passenger")
    plan = choose_horizon(
        Parking(policy="horizon", horizon_version="horizon-v2"),
        car,
        (car,),
        outlook,
        None,
    )
    assert plan.target == 5


def test_first_day_uses_recent_observed_minutes_for_unseen_bins():
    from floorcast.forecast import MINUTE_MS, LiveForecast

    live = LiveForecast(FLOORS[:6], Learning(version="demand-v2"), START)
    for minute in range(9):
        for _ in range(4):
            live.call(minute * MINUTE_MS, 5)
    live.advance(9 * MINUTE_MS)
    outlook = live.parking_outlook()
    assert len(outlook) == 15
    assert all(f.calls_per_minute == 4 for f in outlook)
    car = Position("E1", 0, 2000, tuple(range(6)), "passenger")
    assert (
        choose_horizon(
            Parking(policy="horizon", horizon_version="horizon-v2"),
            car,
            (car,),
            outlook,
            None,
        ).target
        == 5
    )


def test_origin_only_imports_cannot_trigger_live_drift():
    model = DemandModel(FLOORS, Learning(version="demand-v2"))
    for _ in range(100):
        model.seed(START - timedelta(days=7), 1)
    for day in range(5):
        for minute in range(5):
            model.update(START + timedelta(days=day, minutes=minute), (4,) + (0,) * 9)
    assert model.shifts == 0


def test_simulator_executes_a_move_with_real_observations_and_stops():
    from floorcast.config import Building, Elevator
    from floorcast.forecast import LiveForecast
    from floorcast.simulation import Simulation

    building = Building(
        floors=FLOORS[:6],
        cars=(Elevator(start=5, capacity=10),),
        engine="collective",
    )
    sim = Simulation(
        building=building,
        parking=Parking(policy="horizon", horizon_version="horizon-v2"),
        horizon_ms=900000,
        forecast_factory=lambda: LiveForecast(
            building.floors, Learning(version="demand-v2"), START
        ),
    )
    for i in range(20):
        sim.request(str(i), 5, 0, at_ms=i * 5000)
    trace = sim.advance(650000)
    starts = [event for event in trace if event.kind == "parking_started"]
    assert len(starts) == 1
    assert starts[0].car.floor == 0 and starts[0].car.occupancy == 0
    assert sim.car.floor == 5 and sim.car.occupancy == 0
    assert sum(event.count for event in trace if event.kind == "exited") == 20

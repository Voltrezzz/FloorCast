import numpy as np
import pytest

from floorcast.config import Scenario
from floorcast.parking import MedianParking, Position, placement
from floorcast.simulation import Simulation
from scripts.rush_forecast import DATA, START, VALID, WEEK
from scripts.rush_live import MINUTE, RushForecast


def car(key, start, stops=tuple(range(10))):
    return Position(key, start, 2000, stops, "passenger")


def test_single_car_median_is_not_the_mode():
    demand = ((0, 0.4), (4, 0.25), (9, 0.35))
    assert placement((car("E1", 0),), demand) == (4,)
    assert placement((car("E1", 2),), ((0, 0.5), (9, 0.5))) == (2,)


def test_joint_optimum_respects_access_and_breaks_ties_by_travel():
    demand = ((0, 0.45), (1, 0.25), (9, 0.3))
    assert placement((car("E1", 8), car("E2", 1)), demand) == (9, 0)
    assert placement((car("E1", 8, (8, 9)), car("E2", 1, (0, 1))), demand) == (9, 0)
    assert placement((car("E1", 0, (0, 1)),), ((9, 1.0),)) == (0,)


OFFICE = Scenario.model_validate_json((DATA / "office.json").read_bytes()).building
START_AT = START.replace(tzinfo=None) + VALID * 5 * MINUTE


def study(history, model=None, cars=1):
    building = OFFICE.model_copy(
        update={"cars": tuple(OFFICE.cars[0] for _ in range(cars))}
    )
    return Simulation(
        building=building,
        parking=MedianParking(),
        horizon_ms=900_000,
        forecast_factory=lambda: RushForecast(
            building.floors, START_AT, history, model
        ),
    )


def peak():
    history = np.zeros((VALID, 10), dtype=int)
    history[1::WEEK, 5] = 9
    return history


def starts(events):
    return [(e.time_ms, e.car_id) for e in events if e.kind == "parking_started"]


def test_travel_plus_margin_and_one_reservation_replay():
    sim = study(peak(), cars=2)
    events = sim.advance(300_000)
    assert len(starts(events)) == 1
    assert starts(events)[0][0] == 285_000
    assert sorted(car.floor for car in sim.cars.values()) == [0, 5]
    assert [e.time_ms for e in events if e.kind == "parking_landed"][-1] == 295_000
    sim.reset()
    assert sim.advance(300_000) == events


@pytest.mark.parametrize("time", [285_000, 286_000])
def test_real_call_preempts_at_deadline_or_next_landing(time):
    sim = study(peak())
    sim.request("real", 1, 0, at_ms=time)
    events = sim.advance(310_000)
    assert starts(events) == (
        [(295_000, "E1")] if time == 285_000 else [(285_000, "E1")]
    )
    assert next(e.time_ms for e in events if e.kind == "assigned") == (
        time if time == 285_000 else 287_000
    )
    assert not sim.pending


def test_boosted_inputs_are_complete_and_recomputed_once_per_bin():
    class Spy:
        def __init__(self):
            self.inputs = []

        def predict(self, x):
            self.inputs.append(x.copy())
            return np.ones(30)

    model = Spy()
    f = RushForecast(OFFICE.floors, START_AT, peak(), model)
    f.call(1000, 5)
    assert len(f.parking_outlook()) == 15
    f.advance(299999)
    assert len(model.inputs) == 1 and model.inputs[0][5, 5] == 0
    f.call(300000, 5)
    assert f.snapshot()["version"] == "rush-boosted"
    assert len(model.inputs) == 2 and model.inputs[1][5, 5] == 1
    f.coverage(310000, False)
    assert not f.parking_outlook()
    f.coverage(360000, True)
    assert f.predict().fallback
    with pytest.raises(ValueError, match="pre-run"):
        RushForecast(OFFICE.floors, START_AT, peak()[:-1], model)


def test_sparse_weekly_zero_probability_and_cooldown():
    history = peak()
    history[::WEEK, 2] = 10
    sim = study(history)
    sim.forecast.call(0, 8)
    assert starts(sim.advance(40_000)) == [(0, "E1")]
    assert sim.parking_status("E1")["deadline_ms"] == 64_000
    sim.advance(60_000)
    assert np.isfinite(sim.forecast.snapshot()["scores"]["log_loss"])


def test_no_premature_move_for_distant_or_sparse_peak():
    history = np.zeros_like(peak())
    history[2::WEEK, 9] = 10
    history[0, 5] = 1
    sim = study(history)
    assert starts(sim.advance(576_999)) == []
    assert starts(sim.advance(600_000)) == [(577_000, "E1")]
    assert sim.car.floor == 9
    assert starts(sim.advance(800_000)) == []


def test_in_flight_destination_is_fixed_coverage():
    fleet = (car("E1", 9), car("E2", 8))
    demand = ((0, 0.25), (5, 0.7), (9, 0.05))
    assert placement(fleet, demand, frozenset({"E1"})) == (9, 5)

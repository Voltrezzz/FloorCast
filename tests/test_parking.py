from dataclasses import replace

import pytest
from pydantic import ValidationError

from floorcast.config import (
    Building,
    Demand,
    Elevator,
    Floor,
    Learning,
    Parking,
    Scenario,
)
from floorcast.domain import State
from floorcast.forecast import LiveForecast
from floorcast.learning import FloorEstimate, Forecast
from floorcast.parking import Position, choose, delay_ms
from floorcast.simulation import Simulation
from floorcast.viewer import Viewer


def test_call_wins_at_exact_default_deadline():
    sim = Simulation(parking=Parking(policy="lobby"))
    sim.request("first", 0, 2)
    sim.request("tie", 2, 0, at_ms=190_000)
    sim.advance(10_000)
    assert sim.parking_status("E1")["deadline_ms"] == 190_000
    trace = sim.advance(190_000)
    assert [e.kind for e in trace] == [
        "arrival",
        "parking_cancelled",
        "assigned",
        "opening",
    ]
    assert sim.car.state is State.OPENING and sim.car.floor == 2
    assert sim.parking_status("E1")["deadline_ms"] is None


def test_default_timer_is_virtual_and_empty_move_keeps_doors_closed():
    sim = Simulation(parking=Parking(policy="lobby"))
    sim.request("first", 0, 2)
    sim.advance(189_999)
    sim.pause()
    assert sim.play(10_000, 360) == ()
    assert sim.car.floor == 2 and sim.car.state is State.IDLE
    sim.resume()
    travel = sim.advance_until_idle(500_000)
    assert [e.time_ms for e in travel if e.kind == "parking_departed"] == [
        190_000,
        192_000,
    ]
    assert all(e.car.occupancy == 0 and e.kind.startswith("parking_") for e in travel)
    assert sim.now == 194_000 and sim.car.floor == 0 and sim.car.state is State.IDLE
    assert not sim.pending and not sim.parking_pending


def forecast(peak=2, rate=3.0, sd=0.01):
    floors = tuple(FloorEstimate(i, 0.96 if i == peak else 0.02, sd) for i in range(3))
    return Forecast("ready", False, rate, 1, floors)


def fixed_forecast():
    class KnownPeak(LiveForecast):
        def predict(self):
            return forecast()

    return KnownPeak(Building().floors, Learning(), Demand().start())


def test_new_idle_interval_ignores_cancelled_timer_and_reset_clears_motion():
    sim = Simulation(parking=Parking(policy="lobby", idle_seconds=30))
    sim.request("a", 0, 2)
    sim.request("b", 2, 1, at_ms=20_000)
    events = sim.advance(40_000)
    assert not [e for e in events if e.kind == "parking_started"]
    assert sim.parking_status("E1")["deadline_ms"] == 58_000
    sim.advance(59_000)
    assert sim.car.target == 0
    sim.reset()
    assert sim.now == 0 and sim.car.target is None and sim.calls == ()
    assert [e.kind for e in sim.advance(60_000)] == ["parking_decision"]


@pytest.mark.parametrize("time", [12_000, 13_000])
def test_active_service_interrupts_a_move_at_the_next_landing(time):
    sim = Simulation(parking=Parking(policy="lobby", idle_seconds=1))
    sim.request("a", 0, 2)
    sim.request("b", 1, 2, at_ms=time)
    sim.advance(11_000)
    assert sim.car.target == 1 and sim.parking_status("E1")["target"] == 0
    events = sim.advance(21_000)
    assert [(e.time_ms, e.car.floor) for e in events if e.kind == "assigned"] == [
        (13_000, 1)
    ]
    assert [e.kind for e in events if e.source == "parking"] == [
        "parking_landed",
        "parking_cancelled",
    ]
    assert sim.pending == 0 and sim.car.floor == 2
    # Cooldown protects against repeated empty movement, never against work.
    assert sim.parking_status("E1")["deadline_ms"] == 133_000


def test_unavailable_restricted_and_express_cars():
    floors = (
        Floor(number=0, purpose="Lobby"),
        Floor(number=1, purpose="Private", staff_only=True),
        Floor(number=2, purpose="Rooms"),
    )
    building = Building(
        floors=floors,
        cars=(
            Elevator(start=2, available=False),
            Elevator(start=2, floors=(1, 2)),
            Elevator(start=2),
        ),
    )
    sim = Simulation(building=building, parking=Parking(policy="lobby", idle_seconds=1))
    events = sim.advance(5000)
    assert all(e.car_id != "E1" for e in events)
    assert sim.parking_status("E2")["reason"] == "Lobby inaccessible"
    assert [
        (e.car_id, e.car.target) for e in events if e.kind == "parking_departed"
    ] == [("E3", 0)]
    assert sim.cars["E3"].floor == 0
    assert not sim.parking_pending


@pytest.mark.parametrize("policy", ["fixed", "adaptive"])
def test_same_instant_fleet_decisions_reserve_the_peak_once(policy):
    sim = Simulation(
        building=Building(cars=(Elevator(), Elevator())),
        parking=Parking(policy=policy),
        forecast_factory=fixed_forecast,
    )
    deadline = sim.parking_status("E1")["deadline_ms"]
    if policy == "fixed":
        assert deadline == 180_000
    else:
        assert 30_000 <= deadline < 180_000
    events = sim.advance(deadline)
    assert [e.car_id for e in events if e.kind == "parking_started"] == ["E1"]
    assert sim.parking_status("E1")["target"] == 2
    assert sim.parking_status("E2")["target"] is None
    assert sim.cars["E2"].state is State.IDLE
    assert "adjusted saving" in sim.parking_status("E1")["reason"]


CAR = Position("E1", 0, 2000, (0, 1, 2), "passenger")
PEAK = forecast()


def test_restricted_stops_and_group_coverage():
    settings = Parking(policy="fixed")
    at_peak = replace(CAR, id="E2", floor=2)

    def plan(peer):
        return choose(settings, CAR, (CAR, peer), forecast(), None).target

    assert plan(at_peak) is None
    assert plan(replace(at_peak, group="express")) == 2
    limited = replace(CAR, stops=(0, 1))
    assert choose(settings, limited, (limited,), forecast(), None).target is None


@pytest.mark.parametrize("status", ["cold", "prior", "learning", "drift"])
def test_fallback_does_not_act_even_with_strong_prior(status):
    p = Parking(policy="adaptive")
    pred = replace(forecast(), status=status, fallback=True)
    assert choose(p, CAR, (CAR,), pred, None).target is None
    assert delay_ms(p, CAR, pred, 1, 1, 0, None) == 180_000


def test_marginal_gain_must_exceed_cost_uncertainty_and_reversal_margin():
    car = replace(CAR, stops=(0, 2))

    def plan(pred=PEAK, previous=None, **kwargs):
        return choose(Parking(policy="fixed", **kwargs), car, (car,), pred, previous)

    move = plan()
    assert move.target == 2 and move.saving_ms > move.cost_ms == 1000
    assert plan(previous=2, hysteresis_ms=3000).target is None
    assert plan(min_benefit_ms=4000).target is None
    assert plan(move_cost=1).target is None
    assert plan(forecast(sd=0.45)).target is None
    assert plan(forecast(rate=0.01)).target is None
    # Symmetry yields exactly zero. Even a zero cost and margin must not churn.
    assert plan(forecast(peak=1, sd=0), move_cost=0, min_benefit_ms=0).target is None


def test_adaptation_is_bounded_and_uses_observed_pressure_and_uncertainty():
    p = Parking(policy="adaptive")

    def delay(pred=PEAK, free=1, available=1, waiting=0, gap=None):
        return delay_ms(p, CAR, pred, free, available, waiting, gap)

    assert delay(forecast(rate=500)) == 30_000
    assert delay(forecast(rate=0.001)) == 360_000
    assert delay(gap=40_000) > delay() > delay(gap=500)
    assert delay(available=2, waiting=2) > delay(available=2) > delay()
    assert delay(forecast(sd=0.2)) > delay() > delay(forecast(peak=0))


@pytest.mark.parametrize(
    "bad",
    [
        {"idle_seconds": 0},
        {"min_seconds": 60, "max_seconds": 20},
        {"policy": "adaptive", "min_seconds": 181},
        {"move_cost": float("nan")},
        {"cooldown_seconds": -1},
        {"hysteresis_ms": -1},
        {"min_benefit_ms": True},
    ],
)
def test_reject_invalid_configuration(bad):
    with pytest.raises(ValidationError):
        Parking(**bad)


def test_live_forecast_is_causal_and_identical_across_playback_steps():
    def run(step, future):
        sim = Simulation(
            parking=Parking(policy="adaptive"),
            horizon_ms=720_000,
            forecast_factory=lambda: LiveForecast(
                Building().floors, Learning(), Demand().start()
            ),
        )
        for i in range(24):
            sim.request(str(i), 0, 2, at_ms=i * 15_000)
        sim.request("later", future, 2, at_ms=670_000)
        events = []
        for t in range(step, 600_001, step):
            events.extend(sim.advance(t))
        return events, sim.forecast.snapshot()

    events, model = run(600_000, 0)
    assert run(1000, 0) == run(600_000, 1) == (events, model)
    assert model["observed_calls"] == 24 and model["minutes"] == 10
    starts = [e for e in events if e.kind == "parking_started"]
    assert len(starts) == 1 and 355_000 < starts[0].time_ms < 535_000
    assert starts[0].car.floor == 2 and "L2 → L0" in starts[0].reason


def test_absent_calls_do_not_cause_unbounded_speculation():
    run = Viewer(0)
    run.configure(
        0,
        Scenario(
            parking=Parking(policy="fixed"),
            demand=Demand(mode="hybrid", minutes=5, trips_per_person_hour=0),
        ),
    )
    run.advance_to(500_000)
    assert not run.can_play and run.sim.now == 300_000
    assert run.empty_floors == run.parking_moves == 0
    assert [e["time_ms"] for e in run.events] == [180_000, 240_000]
    assert run.forecast.snapshot()["observed_calls"] == 0


def test_paired_run_is_reproducible_and_conserves_passengers():
    from scripts.compare_parking import POLICIES, compare

    rows = compare("concentrated", 17)
    assert rows == compare("concentrated", 17)
    assert tuple(r["policy"] for r in rows) == POLICIES
    assert len({r["served"] for r in rows}) == 1 and rows[0]["served"] > 0
    assert all(
        r["unserved"] == 0 and r["empty_floors"] >= r["parking_floors"] for r in rows
    )
    assert rows[0]["parking_moves"] == 0 and rows[-1]["parking_moves"] > 0


def test_simultaneous_dispatch_claims_eligible_car_before_predictive_timers():
    sim = Simulation(
        building=Building(cars=(Elevator(), Elevator(group="staff"))),
        parking=Parking(policy="fixed"),
        forecast_factory=fixed_forecast,
    )
    sim.request("staff", 0, 1, at_ms=180_000, group="staff", role="staff")
    events = sim.advance(180_000)
    assert [
        (e.kind, e.car_id) for e in events if e.kind in ("assigned", "parking_started")
    ] == [("assigned", "E2"), ("parking_started", "E1")]
    assert sim.cars["E2"].state is State.OPENING


def test_directional_dispatch_uses_last_parking_heading_at_handoff():
    sim = Simulation(
        building=Building(cars=(Elevator(start=2),), policy="directional"),
        parking=Parking(policy="lobby", idle_seconds=1),
    )
    sim.request("up", 1, 2, at_ms=2_000)
    sim.request("down", 1, 0, at_ms=2_000)
    events = sim.advance(3_000)
    assert [e.request_id for e in events if e.kind == "assigned"] == ["down"]
    assert sim.car.floor == 1 and sim.car.state is State.OPENING


@pytest.mark.parametrize("missing", ["count", "origin", "status"])
def test_horizon_requires_complete_uncertainty_and_readiness(missing):
    from floorcast.parking import choose_horizon

    incomplete = {
        "count": replace(PEAK, count_sd=None),
        "origin": replace(PEAK, floors=(FloorEstimate(2, 1.0, None),)),
        "status": replace(PEAK, status="drift"),
    }[missing]
    outlook = (PEAK,) * 14 + (incomplete,)
    plan = choose_horizon(Parking(policy="horizon"), CAR, (CAR,), outlook, None)
    assert plan.target is None


def test_horizon_diagnostics_distinguish_conservative_holds():
    from floorcast.parking import choose_horizon

    def gate(peak=PEAK, fleet=(CAR,), **settings):
        return choose_horizon(
            Parking(policy="horizon", **settings), CAR, fleet, (peak,) * 15, None
        ).gate

    assert gate() == "move"
    assert gate(forecast(rate=1)) == "zero_rate"
    assert gate(forecast(peak=0)) == "nonpositive_saving"
    assert gate(min_benefit_ms=60000) == "margin"
    assert (
        gate(
            fleet=(CAR, replace(CAR, id="E2", floor=1), replace(CAR, id="E3", floor=2))
        )
        == "no_target"
    )


@pytest.mark.parametrize("arrival, assigned", [(1000, 1000), (1500, 3000)])
def test_horizon_yields_to_service_at_deadline_or_next_landing(arrival, assigned):
    class Peak(LiveForecast):
        def parking_outlook(self):
            return (PEAK,) * 15

    sim = Simulation(
        building=Building(engine="collective"),
        parking=Parking(policy="horizon", idle_seconds=1),
        forecast_factory=lambda: Peak(Building().floors, Learning(), Demand().start()),
    )
    sim.request("waiting", 1, 0, at_ms=arrival)
    events = sim.advance(assigned)
    assert [e.time_ms for e in events if e.kind == "assigned"] == [assigned]
    assert sum(e.kind == "parking_started" for e in events) == int(arrival > 1000)
    assert sum(e.kind == "parking_cancelled" for e in events) == 1
    sim.advance(15000)
    assert not sim.pending


def test_paired_parking_diagnostics_and_split_origin_waits():
    from scripts.audit_parking import audit, inputs, worst_origin_ms

    calls = [
        {
            "origin": 0,
            "portions": [{"count": 2, "wait_ms": 10}, {"count": 1, "wait_ms": 40}],
        },
        {"origin": 1, "portions": [{"count": 1, "wait_ms": 19}]},
    ]
    assert worst_origin_ms({"calls": calls}) == 20
    office = dict(inputs())["office"]
    result = audit(office.model_copy(update={"seeds": office.seeds[:1]}))
    assert result["horizon_minus_collective"]["wait_ms"]["pairs"] == 1
    assert result["totals"] == result["runs"][0]["gates"]


def test_audit_replay_excludes_unrelated_policy_overrides():
    from floorcast.benchmarks import Manifest
    from scripts.audit_parking import audit, inputs

    office = dict(inputs())["office"]
    result = audit(
        office.model_copy(
            update={"seeds": (7101,), "policies": ("collective", "congestion")}
        )
    )
    assert result == audit(Manifest.model_validate(result["manifest"]))


@pytest.mark.parametrize("numbers", [(1, 2), (2, 2)])
def test_horizon_rejects_excess_probability_or_duplicate_floors(numbers):
    from floorcast.parking import choose_horizon

    probability = 0.5 if numbers[0] == numbers[1] else 0.95
    floors = tuple(FloorEstimate(n, probability, 0.01) for n in numbers)
    peak = replace(PEAK, floors=floors)
    plan = choose_horizon(Parking(policy="horizon"), CAR, (CAR,), (peak,) * 15, None)
    assert plan.target is None

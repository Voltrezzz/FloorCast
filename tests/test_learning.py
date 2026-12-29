from datetime import datetime, timedelta

import pytest

from floorcast.config import Building, Learning
from floorcast.learning import DemandModel

START = datetime(2026, 1, 5, 8)
MINUTE = timedelta(minutes=1)


def model(**options):
    return DemandModel(Building().floors, Learning(**options))


def test_pure_cold_start_silence_and_no_coverage_are_distinct():
    m = model()
    cold = m.predict(START)
    assert cold.status == "cold" and cold.calls_per_minute is None
    assert all(f.probability is None for f in cold.floors)
    m.update(START, None)
    assert m.predict(START + MINUTE) == cold
    m.update(START + MINUTE, (0, 0, 0))
    quiet = m.predict(START + 2 * MINUTE)
    assert quiet.calls_per_minute == 0 and quiet.count_sd is None
    assert quiet.status == "cold" and quiet.fallback
    assert m.exposure == 1 and m.calls == 0


def test_prior_is_not_an_observation_and_posterior_contracts():
    m = model(cold_start="prior", prior_strength=3, prior_calls_hour=30)
    prior = m.predict(START)
    assert prior.status == "prior" and prior.fallback
    assert m.calls == m.exposure == 0
    assert prior.calls_per_minute == 0.5
    assert prior.count_sd**2 == pytest.approx(0.5 * (1 + 1 / 6))
    assert prior.floors[1].probability > prior.floors[0].probability
    m.update(START, (0, 9, 0))
    forecast = m.predict(START + MINUTE)
    assert forecast.calls_per_minute == pytest.approx(12 / 7)
    assert sum(f.probability for f in forecast.floors) == pytest.approx(1)
    assert forecast.floors[1].probability == pytest.approx(
        (3 * prior.floors[1].probability + 9) / 12
    )
    assert forecast.floors[1].sd < prior.floors[1].sd
    assert m.calls == 9 and m.exposure == 1


def test_chronological_cutoff_rejects_future_labels_and_overlapping_updates():
    m = model()
    m.update(START, (2, 0, 0))
    before = m.predict(START + MINUTE)
    with pytest.raises(ValueError):
        m.predict(START)
    with pytest.raises(ValueError):
        m.update(START, (0, 1, 0))
    assert m.predict(START + MINUTE) == before


@pytest.mark.parametrize("bad", [(0, 1), (-1, 0, 1), (True, 0, 0), (2.0, 0, 0)])
def test_invalid_counts_do_not_change_parameters(bad):
    m = model()
    before = m.parameters()
    with pytest.raises(ValueError):
        m.update(START, bad)
    assert m.parameters() == before


@pytest.mark.parametrize(
    "bad",
    [
        {"cold_start": "auto"},
        {"prior_strength": 0},
        {"prior_calls_hour": float("nan")},
        {"half_life_minutes": True},
        {"half_life_minutes": 0},
    ],
)
def test_invalid_learning_configuration(bad):
    with pytest.raises(ValueError):
        Learning(**bad)


def test_half_life_and_hour_of_week_conditioning():
    m = model(half_life_minutes=1)
    m.update(START, (6, 0, 0))
    m.update(START + MINUTE, (0, 3, 0))
    forecast = m.predict(START + 2 * MINUTE)
    assert forecast.floors[0].probability == forecast.floors[1].probability
    assert forecast.calls_per_minute == pytest.approx(4)
    m = model(half_life_minutes=1440)
    for at, counts in [
        (START, (10, 0, 0)),
        (START + timedelta(hours=1), (0, 20, 0)),
        (START + timedelta(days=5), (0, 0, 10)),
    ]:
        m.update(at, counts)

    def predict(days, hours=0):
        return m.predict(START + timedelta(days=days, hours=hours))

    assert predict(7).floors[0].probability > predict(7).floors[1].probability
    assert predict(7, 1).floors[1].probability > predict(7, 1).floors[0].probability
    assert predict(7, 1).calls_per_minute > predict(7).calls_per_minute
    assert predict(12).floors[2].probability > predict(12).floors[0].probability


@pytest.mark.parametrize("new", [(0, 4, 0), (15, 0, 0)])
def test_shift_detection_adaptation_and_fallback(new):
    m = model()
    for i in range(5):
        m.update(START + i * MINUTE, (4, 0, 0))
    assert not m.predict(START + 5 * MINUTE).fallback
    for i in range(5, 10):
        m.update(START + i * MINUTE, new)
    alert = m.predict(START + 10 * MINUTE)
    assert m.shifts == 1 and alert.status == "drift" and alert.fallback
    assert alert.calls_per_minute == pytest.approx(sum(new))
    assert alert.floors[new.index(max(new))].probability > 0.9
    for i in range(10, 15):
        m.update(START + i * MINUTE, new)
    assert m.predict(START + 15 * MINUTE).status == "ready"
    assert m.calls == 20 + 10 * sum(new)
    assert m.shifts == 1


def test_missing_minutes_do_not_contribute_zeros_or_trigger_a_shift():
    m = model()
    for i in range(5):
        m.update(START + i * MINUTE, (4, 0, 0))
    m.update(START + 5 * MINUTE, None)
    paused = m.predict(START + 6 * MINUTE)
    assert paused.calls_per_minute == pytest.approx(4)
    assert paused.fallback
    for i in range(6, 11):
        m.update(START + i * MINUTE, (0, 4, 0))
    assert m.exposure == 10 and m.shifts == 0


def test_prequential_scores_use_only_previous_minutes():
    from floorcast.forecast import LiveForecast

    stream = LiveForecast(Building().floors, Learning(), START)
    stream.call(0, 0)
    stream.call(59_999, 0)
    assert stream.snapshot()["calls_per_minute"] is None
    stream.call(60_000, 1)
    assert stream.snapshot()["calls_per_minute"] == 2
    assert stream.snapshot()["observed_calls"] == 3
    assert stream.snapshot()["scores"]["minutes"] == 0
    stream.advance(120_000)
    scores = stream.snapshot()["scores"]
    assert scores["minutes"] == 1 and scores["calls"] == 1
    assert scores["mae"] == 1
    # The first two calls were at L0. The L1 call is held out when scored.
    from math import log

    assert scores["log_loss"] == pytest.approx(log(7))
    assert scores["calibration_error"] == pytest.approx(5 / 7)
    with pytest.raises(ValueError):
        stream.call(100, 0)


def test_predictions_ignore_unseen_arrivals_and_private_party_details():
    from floorcast.config import Demand, Scenario
    from floorcast.viewer import Viewer

    def run(seed, party, target):
        v = Viewer(0)
        scenario = Scenario(
            building=Building(capacity=3),
            demand=Demand(mode="hybrid", minutes=30, seed=seed),
        )
        v.configure(0, scenario)
        v.add(0, target, count=party)
        return v

    left, right = run(5, 3, 2), run(77, 1, 1)
    assert left.snapshot()["forecast"] == right.snapshot()["forecast"]
    assert left.forecast.people == right.forecast.people == 0
    left.advance_to(1000)
    right.advance_to(1000)
    assert left.forecast.people == 3 and right.forecast.people == 1


def test_origin_evidence_survives_denial_and_drain_is_not_exposure():
    from floorcast.config import Demand, Scenario
    from floorcast.viewer import Viewer

    v = Viewer(0)
    v.configure(
        0,
        Scenario(
            building=Building(
                cars=({"capacity": 3, "floor_ms": 15000, "floors": [0, 2]},)
            ),
            demand=Demand(mode="hybrid", minutes=1, trips_per_person_hour=0),
        ),
    )
    v.add(1, 2)
    v.advance_to(59_999)
    v.add(2, 0, 3)
    v.advance_to(200_000)
    result = v.snapshot()["forecast"]
    assert v.sim.now > 120_000 and v.unserved == 1
    assert result["minutes"] == 1 and result["observed_calls"] == 2
    assert result["calls_per_minute"] == 2 and result["passengers_per_minute"] == 6
    assert result["boarded_parties"] == 1


def test_time_split_replay_keeps_pre_shift_scores_identical():
    from scripts.compare_forecasts import evaluate, trace

    stable, shifted = trace(211, False), trace(211, True)
    assert stable[:120] == shifted[:120] and stable[120:] != shifted[120:]
    report = evaluate(stable)
    other = evaluate(shifted)
    assert evaluate(trace(211, False)) == report
    assert report["cold"] == other["cold"]
    assert report["validation"] == other["validation"]
    assert report["test"] != other["test"]
    for row in report["test"].values():
        assert row["minutes"] == 60
        assert row["calls"] == sum(sum(row) for row in stable[120:])
        assert row["mae"] >= 0 and 0 <= row["calibration_error"] <= 1


def test_history_without_observed_calls_cannot_enable_adaptive_service():
    m = model(cold_start="prior")
    for i in range(60):
        m.seed(START - timedelta(days=7), 1)
    for i in range(5):
        m.update(START + i * MINUTE, (0, 0, 0))
    result = m.predict(START + 5 * MINUTE)
    assert result.fallback and result.status == "learning"
    assert result.calls_per_minute > 0 and m.calls == 0


def test_live_history_excludes_the_exact_start_boundary():
    from floorcast.forecast import LiveForecast

    with pytest.raises(ValueError, match="precede"):
        LiveForecast(Building().floors, Learning(), START, ((START, 0),))


@pytest.mark.parametrize("operation", ["call", "advance", "coverage"])
def test_live_stream_rejects_reordered_inputs_within_minute(operation):
    from floorcast.forecast import LiveForecast

    stream = LiveForecast(Building().floors, Learning(), START)
    stream.call(65_000, 1)
    before = stream.checkpoint()
    with pytest.raises(ValueError):
        if operation == "call":
            stream.call(64_999, 0)
        elif operation == "coverage":
            stream.coverage(64_999, False)
        else:
            stream.advance(64_999)
    assert stream.checkpoint() == before
    stream.call(65_000, 2)
    assert stream.pending == [0, 1, 1]

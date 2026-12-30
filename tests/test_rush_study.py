from dataclasses import replace

import numpy as np
import pytest

from floorcast.domain import Car, Event, Request
from floorcast.parking import Position
from scripts.rush_forecast import VALID
from scripts.rush_study import MIDNIGHT, POLICIES, SEEDS, Cohort, Oracle, paired, replay


def test_only_oracle_parks_before_isolated_call():
    calls = (Request("trip", 8, 0, 3, 60_000, "synthetic"),)
    for policy in ("oracle", "lobby", "last"):
        trace = replay(policy, calls, VALID, np.empty(0), None)
        starts = [
            (e.time_ms, e.car_id)
            for e in trace
            if e.kind == "parking_started" and e.time_ms < 60_000
        ]
        assert starts == ([(49_000, "E2")] if policy == "oracle" else [])
        assert sum(e.count for e in trace if e.kind == "exited") == 3


def test_oracle_sees_next_strictly_future_call_and_preserves_order():
    car = Position("E1", 0, 2000, tuple(range(10)), "passenger")
    oracle = Oracle(((100, 0), (200, 7), (200, 3), (300, 5)))

    def choose(now):
        return oracle.plan(now, car, (car,), frozenset(), (), 0, 1000)[0].target

    assert choose(100) == 7
    assert choose(200) == 5
    assert choose(300) is None


def test_window_arrival_cohort_waits_through_drain_and_empty_departures():
    arrival = Event(0, 100, "arrival", "a", Car(), count=4)
    events = (
        arrival,
        replace(arrival, kind="parking_departed", car=Car(target=3)),
        replace(arrival, kind="departed", car=Car(target=8, occupancy=1)),
        replace(arrival, kind="boarded", time_ms=30_100, count=3, wait_ms=30_000),
        replace(arrival, kind="boarded", time_ms=32_100, count=1, wait_ms=32_000),
        replace(arrival, kind="arrival", time_ms=32_100, request_id="b"),
        replace(arrival, kind="departed", time_ms=32_100, car=Car(target=7)),
    )
    group = Cohort()
    group.add(events, 100, 32_100)
    assert group.metrics() == {
        "passengers": 4,
        "windows": 1,
        "waiting": 1,
        "onboard": 3,
        "mean_s": 30.5,
        "p95_s": 32,
        "over30_pct": 25,
        "empty_floors": 3,
    }


def test_midnight_waiting_is_measured_immediately_before_cutoff():
    calls = (Request("trip", 0, 1, 1, MIDNIGHT - 1000, "synthetic"),)
    trace = replay("last", calls, VALID, np.empty(0), None)
    group = Cohort()
    group.add(trace, 0, MIDNIGHT)
    assert group.waiting == 1 and group.onboard == 0
    assert group.waits == [1000]


def test_paired_intervals_use_seeds_not_passengers():
    runs = [
        {
            "seed": s,
            "sha256": str(s),
            "scores": [
                {
                    "week": w,
                    "window": name,
                    "policy": p,
                    "passengers": s,
                    "windows": 7 if name == "day" else 5,
                    "mean_s": s * 10 + (s - 42 if p == "boosted" else 0),
                    "p95_s": 1000,
                    "over30_pct": 0,
                    "empty_floors": 0,
                }
                for w in (11, 12)
                for name in ("day", "morning", "exit")
                for p in POLICIES
            ],
        }
        for s in reversed(SEEDS)
    ]
    means, deltas = paired(runs)
    assert len(means) == 30 and len(deltas) == 240
    d = next(
        x
        for x in deltas
        if x["policy"] == "boosted"
        and x["baseline"] == "last"
        and x["metric"] == "mean_s"
    )
    assert d["pairs"] == 10 and d["delta"] == 4.5
    assert d["low95"] == pytest.approx(4.5 - 2.26216 * (11 / 12) ** 0.5)
    assert d["high95"] == pytest.approx(4.5 + 2.26216 * (11 / 12) ** 0.5)
    with pytest.raises(ValueError, match="independent"):
        paired(runs[:-1])
    runs[0]["scores"][1]["passengers"] += 1
    with pytest.raises(ValueError, match="Unmatched"):
        paired(runs)
    runs[0]["scores"][1]["passengers"] -= 1
    for row in runs[0]["scores"]:
        row["windows"] = 5
    with pytest.raises(ValueError, match="window count"):
        paired(runs)

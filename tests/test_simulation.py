import json
from dataclasses import asdict
from pathlib import Path
from random import Random

import pytest
from jsonschema import Draft7Validator

from floorcast.domain import Car, State
from floorcast.simulation import Simulation


def test_ten_second_trip():
    sim = Simulation()
    sim.request("r1", 0, 2)
    trace = sim.advance(10_000)
    assert [(event.time_ms, event.kind) for event in trace] == [
        (0, "arrival"),
        (0, "assigned"),
        (0, "opening"),
        (1000, "open"),
        (1000, "boarded"),
        (2000, "closing"),
        (3000, "closed"),
        (3000, "departed"),
        (7000, "landed"),
        (7000, "opening"),
        (8000, "open"),
        (8000, "exited"),
        (9000, "closing"),
        (10000, "closed"),
        (10000, "idle"),
    ]
    assert trace[4].wait_ms == 1000
    assert trace[11].ride_ms == 7000
    assert sim.car.floor == 2
    assert sim.car.occupancy == sim.pending == 0


@pytest.mark.parametrize("speed", [1, 10, 60, 360])
def test_playback_and_reset(speed):
    sim = Simulation()
    sim.request("r", 0, 2)
    expected = sim.advance(18_000)
    sim.reset()
    assert sim.now == sim.pending == 0 and not sim.calls
    sim.request("r", 0, 2)
    first = sim.play(3600 // speed, speed)
    assert sim.car.state is State.MOVING and sim.car.target == 2
    sim.pause()
    assert sim.advance(18_000) == sim.play(100, speed) == ()
    assert sim.now == 3600
    sim.resume()
    assert first + sim.play(14400 // speed, speed) == expected
    assert sim.now == 18_000


def test_full_car_defers_and_ties_follow_insertion_order():
    sim = Simulation()
    sim.request("future", 1, 0, at_ms=10_000)
    sim.request("first", 0, 2)
    sim.request("z", 0, 1, at_ms=1500)
    sim.request("a", 0, 2, at_ms=1500)
    early = sim.advance(9999)
    assert [e.request_id for e in early if e.kind == "assigned"] == ["first"]
    assert all(
        e.car.occupancy == 1 for e in early if e.kind == "arrival" and e.time_ms == 1500
    )
    assert len(sim.calls) == 3
    trace = early + sim.advance(60_000)
    for kind in ("assigned", "boarded", "exited"):
        assert [e.request_id for e in trace if e.kind == kind] == [
            "first",
            "z",
            "a",
            "future",
        ]
    assert [e.kind for e in trace if e.time_ms == 10000] == [
        "closed",
        "arrival",
        "idle",
        "assigned",
        "departed",
    ]
    assert sim.pending == 0
    assert sim.advance(60_000) == ()


def test_observation_contract_and_inclusive_horizon():
    sim = Simulation()
    sim.request("destination_2", 0, 2)
    sim.request("later", 2, 1, at_ms=1000)
    assert sim.calls == ()
    assert sim.advance(999)[-1].kind == "opening"
    assert len(sim.calls) == 1
    assert [e.kind for e in sim.advance(1000)] == ["open", "arrival", "boarded"]
    schema = json.loads(
        (Path(__file__).parents[1] / "contracts/hall-call.schema.json").read_text()
    )
    for seq, call in enumerate(sim.calls):
        Draft7Validator(schema).validate(asdict(call))
        assert call.seq == seq
    assert sim.calls[0].request_id != "destination_2"
    assert sim.calls[1].direction == "down"
    other = Simulation()
    other.request("another", 0, 1)
    other.advance(0)
    assert other.calls == sim.calls[:1]


def test_manual_request_after_advancing_and_reset_mid_trip():
    sim = Simulation()
    sim.advance(500)
    sim.request("now", 2, 0)
    assert sim.advance(500)[-1].car.target == 2
    sim.advance(5500)
    assert sim.car.occupancy == 1
    sim.reset()
    assert sim.car == Car()
    assert sim.advance(20_000) == ()


@pytest.mark.parametrize(
    "origin,destination,count",
    [
        (-1, 2, 1),
        (0, 3, 1),
        (1, 1, 1),
        (True, 2, 1),
        (0, 1.0, 1),
        (0, 2, 0),
        (0, 2, 2),
        (0, 2, -1),
        (0, 2, True),
        (0, 2, 1.5),
    ],
)
def test_invalid_trip_is_atomic(origin, destination, count):
    sim = Simulation()
    with pytest.raises(ValueError):
        sim.request("r", origin, destination, count=count)
    assert sim.pending == 0
    sim.request("r", 0, 1)
    with pytest.raises(ValueError):
        sim.request("r", 1, 2)
    assert sim.pending == 1


def test_unavailable_and_invalid_clock_commands():
    sim = Simulation(available=False)
    with pytest.raises(ValueError):
        sim.request("r", 1, 2)
    assert sim.advance(100) == ()
    assert sim.pending == 0
    sim = Simulation()
    sim.advance(100)
    with pytest.raises(ValueError):
        sim.request("r", 0, 2, at_ms=99)
    for invalid in (0, -1, True, 1.5, 2**53):
        with pytest.raises(ValueError):
            sim.advance(invalid)
    with pytest.raises(ValueError):
        sim.play(1, 0)
    assert sim.now == 100


def test_car_safety_guards():
    car = Car()
    with pytest.raises(ValueError):
        car.transfer(1)
    with pytest.raises(ValueError):
        car.transition(State.MOVING, 0)
    with pytest.raises(ValueError):
        Car(available=False).transition(State.OPENING)
    moving = car.transition(State.MOVING, 1)
    with pytest.raises(ValueError):
        moving.transition(State.OPENING)
    opened = car.transition(State.OPENING).transition(State.OPEN)
    with pytest.raises(ValueError):
        opened.transition(State.MOVING, 1)
    with pytest.raises(ValueError):
        opened.transfer(-1)
    full = opened.transfer(1)
    with pytest.raises(ValueError):
        full.transfer(1)
    with pytest.raises(ValueError):
        full.transition(State.CLOSING).transition(State.CLOSED).transition(State.IDLE)


def test_seeded_batch_is_independent_of_advance_intervals():
    rng = Random(71)
    sim = Simulation()
    replay = Simulation()
    for index in range(100):
        origin, destination = rng.sample(range(3), 2)
        at_ms = rng.randrange(20) * 1000
        for run in (sim, replay):
            run.request(str(index), origin, destination, at_ms=at_ms)
    expected = sim.advance(1_500_000)
    actual = tuple(e for t in range(0, 1_500_001, 500) for e in replay.advance(t))
    assert actual == expected
    assert sim.pending == replay.pending == 0
    onboard = set()
    completed = set()
    for seq, event in enumerate(actual):
        assert event.seq == seq
        if event.kind == "boarded":
            assert not onboard and event.request_id not in completed
            onboard.add(event.request_id)
        if event.kind == "exited":
            onboard.remove(event.request_id)
            completed.add(event.request_id)
        assert len(onboard) == event.car.occupancy
    assert len(completed) == 100

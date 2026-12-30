"""Export a small pair of event tracks from the held-out office example."""

import json
from dataclasses import replace
from pathlib import Path
from sys import argv

from threadpoolctl import threadpool_limits

from floorcast.benchmark_metrics import summarize
from floorcast.domain import Event, Request
from floorcast.forecast import MINUTE_MS
from floorcast.learning import MINUTE
from floorcast.parking import MedianParking
from floorcast.simulation import Simulation
from scripts.rush_forecast import DATA, DAY, FLOORS, START, VALID, fit, read_minutes
from scripts.rush_live import RushForecast
from scripts.rush_study import OFFICE, load_days

START_MINUTE = 17 * 60 + 50
HORIZON = 30 * MINUTE_MS


def track(events: tuple[Event, ...], requests: tuple[Request, ...]) -> dict:
    summary = summarize(
        OFFICE, requests, events, 0, max(HORIZON, events[-1].time_ms), 30_000
    )
    cars = {
        f"E{i}": [(0, c.start, 0, "idle", None)] for i, c in enumerate(OFFICE.fleet, 1)
    }
    moves = []
    stats = [(0, 0, 0, None, 0)]
    waiting = served = boarded = wait_ms = empty = 0
    for e in events:
        if e.kind == "arrival":
            waiting += e.count
        if e.kind == "boarded":
            waiting -= e.count
            boarded += e.count
            wait_ms += e.count * e.wait_ms
        if e.kind == "exited":
            served += e.count
        if e.kind == "parking_started":
            moves.append((e.time_ms, e.car_id, e.reason))
        if e.kind in ("departed", "parking_departed") and not e.car.occupancy:
            empty += abs(e.car.floor - e.car.target)
        metrics = (
            waiting,
            served,
            wait_ms / boarded / 1000 if boarded else None,
            empty,
        )
        if metrics != stats[-1][1:]:
            stats.append((e.time_ms, *metrics))
        if e.car_id and e.kind not in (
            "arrival",
            "parking_decision",
            "parking_cancelled",
            "parking_started",
        ):
            car = e.car
            action = "parking" if e.kind == "parking_departed" else car.state.value
            state = (car.floor, car.occupancy, action, car.target)
            if cars[e.car_id][-1][1:] != state:
                cars[e.car_id].append((e.time_ms, *state))
    if (
        waiting
        or served != sum(r.count for r in requests)
        or empty != summary["metrics"]["empty_floors"]
    ):
        raise ValueError("Replay did not balance")
    return {"cars": cars, "stats": stats, "moves": moves}


def comparison() -> dict:
    path = DATA / "calls.csv"
    bins = read_minutes(path).reshape(-1, 5, FLOORS).sum(axis=1)
    first = VALID + START_MINUTE // 5
    start = START.replace(tzinfo=None) + first * 5 * MINUTE
    offset = START_MINUTE * MINUTE_MS
    requests = tuple(
        replace(r, time_ms=r.time_ms - offset)
        for r in load_days(path)[VALID // DAY]
        if offset <= r.time_ms < offset + HORIZON
    )
    with threadpool_limits(limits=1):
        model = fit(bins[:VALID])
    forecasts = []

    def run(predict: bool) -> dict:
        sim = Simulation(
            building=OFFICE,
            horizon_ms=HORIZON,
            parking=MedianParking() if predict else None,
            forecast_factory=(
                lambda: RushForecast(OFFICE.floors, start, bins[:first], model)
            )
            if predict
            else None,
        )
        for r in requests:
            sim.request(
                r.request_id,
                r.origin,
                r.destination,
                count=r.count,
                at_ms=r.time_ms,
                source=r.source,
            )
        events = []
        for t in range(0, HORIZON, 5 * MINUTE_MS):
            events.extend(sim.advance(t))
            if sim.forecast:
                f = sim.forecast.predict()
                forecasts.append(
                    (t, f.calls_per_minute * 5, [p.probability for p in f.floors])
                )
        events.extend(sim.advance(HORIZON))
        events.extend(sim.advance_until_idle(HORIZON + 10 * MINUTE_MS))
        return track(tuple(events), requests)

    baseline = run(False)
    boosted = run(True)
    return {
        "start": start.isoformat(),
        "duration": HORIZON,
        "end": max(
            HORIZON,
            *(
                row[-1][0]
                for side in (baseline, boosted)
                for row in side["cars"].values()
            ),
        ),
        "calls": [(r.time_ms, r.origin, r.destination, r.count) for r in requests],
        "baseline": baseline,
        "boosted": boosted,
        "forecasts": forecasts,
    }


if __name__ == "__main__":
    Path(argv[1]).write_text(
        json.dumps(comparison(), separators=(",", ":"), allow_nan=False)
    )

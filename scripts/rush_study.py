"""Matched held-out office simulations. See docs/RUSH_PROTOCOL.md."""

import argparse
import csv
import json
from bisect import bisect_right
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from math import ceil
from multiprocessing import get_context
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from floorcast.benchmark_metrics import interval, summarize
from floorcast.config import Parking, Scenario
from floorcast.domain import Event, Request
from floorcast.forecast import MINUTE_MS
from floorcast.learning import MINUTE, Forecast
from floorcast.parking import MARGIN_MS, REVIEW_MS, Decision, MedianParking, Position
from floorcast.simulation import Simulation
from scripts.make_dataset import write_calls
from scripts.rush_forecast import DATA, DAY, FLOORS, START, VALID, fit, read_minutes
from scripts.rush_live import RushForecast

OFFICE = Scenario.model_validate_json((DATA / "office.json").read_bytes()).building
MIDNIGHT = 1440 * MINUTE_MS
POLICIES = ("last", "lobby", "weekly", "boosted", "oracle")
SEEDS = tuple(range(42, 52))


@dataclass(frozen=True)
class Oracle(MedianParking):
    arrivals: tuple[tuple[int, int], ...]

    def plan(
        self,
        now: int,
        car: Position,
        fleet: tuple[Position, ...],
        fixed: frozenset[str],
        outlook: tuple[Forecast, ...],
        until_bin_ms: int,
        remaining_ms: int,
    ) -> tuple[Decision, int]:
        index = bisect_right(self.arrivals, now, key=lambda pair: pair[0])
        if index == len(self.arrivals):
            return Decision(None, "No future call"), REVIEW_MS
        at, origin = self.arrivals[index]
        review = min(REVIEW_MS, at - now)
        choices = [
            c
            for c in fleet
            if origin in c.stops and (c.id not in fixed or c.floor == origin)
        ]
        if (
            not choices
            or min(choices, key=lambda c: (c.travel(origin), c.id)) != car
            or car.floor == origin
        ):
            return Decision(None, "Next call covered elsewhere or here"), review
        delay = at - now - car.travel(origin) - MARGIN_MS
        if delay > 0:
            return Decision(None, "Await next call departure"), min(delay, review)
        return Decision(origin, "Oracle next call"), review


def load_days(path: Path) -> dict[int, list[Request]]:
    days = defaultdict(list)
    with path.open() as f:
        for row in csv.DictReader(f):
            elapsed = datetime.fromisoformat(row["timestamp"]) - START
            if elapsed.days >= VALID // DAY:
                days[elapsed.days].append(
                    Request(
                        row["event_id"],
                        int(row["origin"]),
                        int(row["destination"]),
                        int(row["passenger_count"]),
                        elapsed.seconds * 1000,
                        "synthetic",
                    )
                )
    return days


def replay(
    policy: str,
    requests: tuple[Request, ...],
    first: int,
    history: np.ndarray,
    model: HistGradientBoostingRegressor | None,
) -> tuple[Event, ...]:
    factory = None
    if policy == "oracle":
        parking = Oracle(tuple((r.time_ms, r.origin) for r in requests))
    elif policy in ("weekly", "boosted"):
        parking = MedianParking()
        start = START.replace(tzinfo=None) + first * 5 * MINUTE
        if policy == "boosted" and model is None:
            raise ValueError("Missing trained estimator")

        def factory():
            return RushForecast(
                OFFICE.floors, start, history, model if policy == "boosted" else None
            )
    else:
        parking = Parking(policy=policy)
    sim = Simulation(
        building=OFFICE, parking=parking, horizon_ms=MIDNIGHT, forecast_factory=factory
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
    events = sim.advance(MIDNIGHT) + sim.advance_until_idle(MIDNIGHT + 60 * MINUTE_MS)
    if sim.pending or sim.parking_pending:
        raise ValueError("Incomplete drain")
    if [
        (e.request_id, e.time_ms, e.origin, e.destination, e.count)
        for e in events
        if e.kind == "arrival"
    ] != [
        (r.request_id, r.time_ms, r.origin, r.destination, r.count) for r in requests
    ]:
        raise ValueError("Changed arrivals")
    summary = summarize(OFFICE, requests, events, 0, sim.now, 30_000)
    if any(row["unserved_people"] for row in summary["calls"]):
        raise ValueError("Unserved passengers")
    return events


@dataclass
class Cohort:
    waits: list[int] = field(default_factory=list)
    windows: int = 0
    empty: int = 0
    waiting: int = 0
    onboard: int = 0

    def add(self, events: tuple[Event, ...], start: int, end: int) -> None:
        self.windows += 1
        included = set()
        for e in events:
            inside = start <= e.time_ms < end
            if inside and e.kind == "arrival":
                included.add(e.request_id)
                self.waiting += e.count
            if e.request_id in included:
                if e.kind == "boarded":
                    self.waits.extend([e.wait_ms] * e.count)
                    if inside:
                        self.waiting -= e.count
                        self.onboard += e.count
                elif e.kind == "exited" and inside:
                    self.onboard -= e.count
            if (
                (inside or (end == MIDNIGHT and e.time_ms >= end))
                and e.kind in ("departed", "parking_departed")
                and not e.car.occupancy
            ):
                self.empty += abs(e.car.target - e.car.floor)

    def metrics(self) -> dict:
        n = len(self.waits)
        if not n:
            raise ValueError("Empty cohort")
        return {
            "passengers": n,
            "windows": self.windows,
            "waiting": self.waiting,
            "onboard": self.onboard,
            "mean_s": mean(self.waits) / 1000,
            "p95_s": sorted(self.waits)[ceil(0.95 * n) - 1] / 1000,
            "over30_pct": 100 * sum(x > 30000 for x in self.waits) / n,
            "empty_floors": self.empty / self.windows,
        }


def run(seed: int) -> dict:
    with TemporaryDirectory() as folder:
        path = Path(folder) / "calls.csv"
        write_calls(path, seed)
        digest = sha256(path.read_bytes()).hexdigest()
        bins = read_minutes(path).reshape(-1, 5, FLOORS).sum(axis=1)
        days = load_days(path)
    with threadpool_limits(limits=1):
        model = fit(bins[:VALID])
        groups = defaultdict(Cohort)
        for day in range(70, 84):
            week = day // 7 + 1
            first = day * DAY
            requests = tuple(days[day])
            peak = (18 if week == 11 else 17) * 60
            for policy in POLICIES:
                trace = replay(policy, requests, first, bins[:first], model)
                groups[week, "day", policy].add(trace, 0, MIDNIGHT)
                if day % 7 < 5:
                    groups[week, "morning", policy].add(
                        trace, 500 * MINUTE_MS, 580 * MINUTE_MS
                    )
                    groups[week, "exit", policy].add(
                        trace, (peak - 10) * MINUTE_MS, (peak + 30) * MINUTE_MS
                    )
            print(seed, day, flush=True)
    return {
        "seed": seed,
        "sha256": digest,
        "leaves": model.max_leaf_nodes,
        "scores": [
            dict(week=w, window=window, policy=p, **group.metrics())
            for (w, window, p), group in groups.items()
        ],
    }


METRICS = ("mean_s", "p95_s", "over30_pct", "empty_floors")


def paired(runs: list[dict]) -> tuple[list[dict], list[dict]]:
    """Each input stream contributes one summary per window and policy."""
    scores = defaultdict(dict)
    if sorted(r["seed"] for r in runs) != list(SEEDS) or len(
        {r["sha256"] for r in runs}
    ) != len(SEEDS):
        raise ValueError("Expected all independent study seeds")
    for r in runs:
        for row in r["scores"]:
            key = row["week"], row["window"], row["policy"]
            if row["windows"] != (7 if row["window"] == "day" else 5):
                raise ValueError("Invalid window count for the frozen study")
            group = scores[key]
            if r["seed"] in group:
                raise ValueError("Duplicate seed in group")
            group[r["seed"]] = row
    means = []
    comparisons = []
    for week in (11, 12):
        for window in ("day", "morning", "exit"):
            for i, policy in enumerate(POLICIES):
                group = scores[week, window, policy]
                if set(group) != set(SEEDS):
                    raise ValueError("Incomplete policy results")
                means.append(
                    {
                        "week": week,
                        "window": window,
                        "policy": policy,
                        **{m: mean(group[s][m] for s in SEEDS) for m in METRICS},
                    }
                )
                for base in POLICIES[:i]:
                    ref = scores[week, window, base]
                    if any(
                        (group[s]["passengers"], group[s]["windows"])
                        != (ref[s]["passengers"], ref[s]["windows"])
                        for s in SEEDS
                    ):
                        raise ValueError("Unmatched cohorts")
                    for m in METRICS:
                        stats = interval([group[s][m] - ref[s][m] for s in SEEDS])
                        lo, hi = stats["ci95"]
                        comparisons.append(
                            {
                                "week": week,
                                "window": window,
                                "policy": policy,
                                "baseline": base,
                                "metric": m,
                                "pairs": stats["pairs"],
                                "delta": stats["delta"],
                                "low95": lo,
                                "high95": hi,
                            }
                        )
    return means, comparisons


def report(runs: list[dict], output: Path) -> None:
    means, deltas = paired(runs)
    output.mkdir(exist_ok=True, parents=True)
    for name, rows in (("means", means), ("paired", deltas)):
        with (output / f"{name}.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=list(rows[0]), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
    (output / "seeds.json").write_text(
        json.dumps(runs, indent=2, allow_nan=False) + "\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument(
        "--from-seeds",
        type=Path,
        help="Recalculate summaries from an existing seeds.json",
    )
    args = parser.parse_args()
    if args.from_seeds:
        runs = json.loads(args.from_seeds.read_text())
    else:
        with ProcessPoolExecutor(
            max_workers=args.workers, mp_context=get_context("spawn")
        ) as pool:
            runs = list(pool.map(run, SEEDS))
    report(runs, args.output)


if __name__ == "__main__":
    main()

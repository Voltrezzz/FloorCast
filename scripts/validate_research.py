"""Frozen synthetic protocol. Run with an output directory outside the repo."""

import argparse
import json
from pathlib import Path
from statistics import mean

from floorcast.benchmark_metrics import compare
from floorcast.benchmarks import Manifest, report
from floorcast.config import Building, Demand, Elevator, Floor, Scenario, TrafficPeriod
from floorcast.maintenance import Withdraw

SEEDS = tuple(range(61201, 61221))
ARMS = ("fcfs", "nearest", "collective", "scan", "look", "lobby", "adaptive", "horizon")


def studies():
    for label, multiplier in (
        ("steady", 1.0),
        ("peak", 3.5),
        ("irregular", 2.2),
        ("withdrawal", 2.8),
        ("congestion", 3.5),
    ):
        periods = (
            (
                TrafficPeriod(
                    start_hour=8, end_hour=9, multiplier=multiplier, destination="Lobby"
                ),
                TrafficPeriod(
                    start_hour=10, end_hour=11, multiplier=0.25, origin="Lobby"
                ),
                TrafficPeriod(
                    start_hour=12, end_hour=13, multiplier=multiplier, origin="Lobby"
                ),
            )
            if label != "steady"
            else ()
        )
        scenario = Scenario(
            building=Building(
                category="office",
                name=label,
                engine="collective",
                floors=tuple(
                    Floor(
                        number=n,
                        purpose="Office" if n else "Lobby",
                        occupants=18 if n else 5,
                    )
                    for n in range(8)
                ),
                cars=(Elevator(capacity=3, floor_ms=7000),)
                if label == "congestion"
                else (Elevator(capacity=5, start=0), Elevator(capacity=5, start=7)),
            ),
            demand=Demand(
                mode="automatic",
                minutes=390,
                starts_at="2026-02-11T07:30",
                trips_per_person_hour=0.37,
                max_party=3,
                periods=periods,
            ),
        )
        yield (
            label,
            Manifest(
                version=2,
                scenario=scenario,
                seeds=tuple(range(61301, 61321)) if label == "congestion" else SEEDS,
                policies=ARMS,
                train_minutes=30,
                withdrawal=Withdraw(
                    car_id="E2",
                    reason="Scheduled failure",
                    start_ms=9000000,
                    end_ms=12600000,
                )
                if label == "withdrawal"
                else None,
            ),
        )


def compact_study(data: dict) -> dict:
    """Retain seed-level outcomes, pairing evidence and contrasts against collective."""
    arms = {
        policy: [r for r in data["runs"] if r["policy"] == policy]
        for policy in data["manifest"]["policies"]
    }
    manifest = data["manifest"]
    seeds = manifest["seeds"]
    if len(data["runs"]) != len(seeds) * len(arms):
        raise ValueError("Unexpected policy trial count")
    reference = arms["collective"]
    controls = data["healthy"]
    policy = manifest["policies"][-1]
    expected = [(seed, policy) for seed in seeds] if manifest["withdrawal"] else []
    if [(row["seed"], row["policy"]) for row in controls] != expected:
        raise ValueError("Healthy controls do not match the withdrawal design")
    effect = compare(controls, arms[policy]) if controls else None
    if effect != data["maintenance_effect"]:
        raise ValueError("Inconsistent withdrawal effect")
    for row in data["runs"] + data["healthy"]:
        m = row["metrics"]
        if (
            m["served"] + m["unserved_people"] != m["arrived"]
            or m["onboard_at_cutoff"] + m["waiting_at_cutoff"]
            != m["unresolved_at_cutoff"]
            or m["occupied_floors"] + m["empty_floors"]
            != sum(c["travel_floors"] for c in row["cars"].values())
        ):
            raise ValueError("Inconsistent study totals")
    summary = {}
    for name, rows in arms.items():
        if [r["seed"] for r in rows] != data["manifest"]["seeds"]:
            raise ValueError("Missing or reordered study seeds")
        summary[name] = {
            "effective": rows[0]["effective"],
            "means": {
                k: mean(r["metrics"][k] for r in rows)
                if all(r["metrics"][k] is not None for r in rows)
                else None
                for k in rows[0]["metrics"]
            },
            "minus_collective": compare(reference, rows)
            if name != "collective"
            else None,
        }
    return {
        "revision": data.get("revision"),
        **{key: data[key] for key in ("manifest", "locks", "maintenance_effect")},
        "policies": summary,
        **{
            group: [
                {k: r[k] for k in ("seed", "policy", "events", "traffic", "metrics")}
                for r in data[group]
            ]
            for group in ("runs", "healthy")
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--study", choices=[name for name, _ in studies()])
    parser.add_argument(
        "--metrics-v5",
        action="store_true",
        help="Write compact v5 reports with paired comparisons against collective",
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, spec in studies():
        if args.study and args.study != name:
            continue
        if args.metrics_v5:
            spec = spec.model_copy(update={"version": 5})
        data = report(spec)
        if args.metrics_v5:
            data = compact_study(data)
        filename = f"{name}-v5.json" if args.metrics_v5 else f"{name}.json"
        (args.output / filename).write_text(json.dumps(data, allow_nan=False))
        print(f"{name}: {len(data['runs'])} policy trials", flush=True)

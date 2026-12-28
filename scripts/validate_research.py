"""Frozen synthetic protocol. Run with an output directory outside the repo."""

import argparse
import json
from pathlib import Path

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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--study", choices=[name for name, _ in studies()])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, spec in studies():
        if args.study and args.study != name:
            continue
        data = report(spec)
        (args.output / f"{name}.json").write_text(json.dumps(data, allow_nan=False))
        print(f"{name}: {len(data['runs'])} policy trials", flush=True)

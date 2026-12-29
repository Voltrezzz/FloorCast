"""Offline calibration on synthetic conditions or a supplied observation export."""

import argparse
import json
import subprocess
from collections import Counter
from csv import Error as CSVError
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfoNotFoundError

from floorcast.benchmark_metrics import interval
from floorcast.calibration import HORIZONS, MODELS, WEEKS, Window, evaluate
from floorcast.calibration_input import observed, read_study_json
from floorcast.config import Demand, Scenario
from floorcast.datasets import MAX_BYTES
from floorcast.demand import generate
from floorcast.forecast import MINUTE_MS
from floorcast.profiles import preset

CONDITIONS = ("office", "hospital", "early_end", "gap")
STRESS = ("calibration_gap", "early_end_calibration_gap")
SEEDS = range(73101, 73121)


def scenario_for(condition: str) -> Scenario:
    scenario = preset("hospital" if condition == "hospital" else "office")
    demand = scenario.demand.model_copy(
        update={"minutes": 240, "trips_per_person_hour": 0.14}
    )
    return scenario.model_copy(update={"demand": demand})


def synthetic(scenario: Scenario, condition: str, seed: int) -> list[Window]:
    windows = []
    demand = scenario.demand
    floors = scenario.building.floor_numbers
    for week in range(WEEKS):
        start = demand.start() + timedelta(weeks=week)
        inputs = demand.model_dump()
        inputs.update(
            seed=seed + week * 1000, starts_at=start.isoformat(timespec="minutes")
        )
        if (
            condition in ("early_end", "early_end_calibration_gap")
            and week == WEEKS - 1
        ):
            inputs["periods"][0]["end_hour"] = 9
        rows = [[0] * len(floors) for _ in range(demand.minutes)]
        for call in generate(
            scenario.model_copy(update={"demand": Demand.model_validate(inputs)})
        ):
            rows[call.time_ms // MINUTE_MS][floors.index(call.origin)] += 1
        window: Window = [tuple(row) for row in rows]
        if condition == "gap" and week == 3:
            window[60:120] = [None] * 60
        if condition in STRESS and week == WEEKS - 2:
            window[60:120] = [None] * 60
        windows.append(window)
    return windows


def summarize(trials: list[dict]) -> dict:
    summary = {}
    for span in HORIZONS:
        runs = [trial["horizons"][str(span)] for trial in trials]
        values = {}
        for model in (*MODELS, "selected"):
            points = [
                r["test"][r["selected"] if model == "selected" else model] for r in runs
            ]
            values[model] = {key: mean(p[key] for p in points) for key in points[0]}
            values[model]["mae_vs_floorcast"] = interval(
                [
                    p["mae"] - r["test"]["floorcast"]["mae"]
                    for p, r in zip(points, runs, strict=True)
                ]
            )
        summary[str(span)] = {
            "validation_wins": dict(Counter(r["selected"] for r in runs)),
            "test": values,
        }
    return summary


def benchmark(*, stress: bool = False) -> dict:
    results = {}
    for condition in CONDITIONS + STRESS if stress else CONDITIONS:
        scenario = scenario_for(condition)
        trials = []
        for seed in SEEDS:
            windows = synthetic(scenario, condition, seed)
            trials.append(
                {
                    "seed": seed,
                    "windows_sha256": sha256(json.dumps(windows).encode()).hexdigest(),
                    **evaluate(scenario, windows),
                }
            )
        results[condition] = {
            "scenario": scenario.model_dump(),
            "trials": trials,
            "summary": summarize(trials),
        }
    return {"source": "synthetic", "conditions": results}


def read_input(path: Path, limit: int) -> bytes:
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise BufferError("Input exceeds size limit")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--observed", nargs=2, type=Path, metavar=("STUDY_JSON", "DATASET_CSV")
    )
    parser.add_argument(
        "--uptime", type=Path, help="CSV of independently observed recording intervals"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--require-preflight",
        type=Path,
        metavar="CHECK_JSON",
        help="Score only if the full check-only report still matches",
    )
    mode.add_argument(
        "--check-only",
        action="store_true",
        help="Validate inputs and coverage without scoring",
    )
    parser.add_argument(
        "--stress",
        action="store_true",
        help="Include paired synthetic calibration outages with and without a test shift",
    )
    args = parser.parse_args()
    if args.stress and args.observed:
        parser.error("--stress is for synthetic studies only")
    if not args.observed and (args.uptime or args.check_only or args.require_preflight):
        parser.error(
            "--uptime, --check-only and --require-preflight require --observed"
        )
    root = Path(__file__).resolve().parents[1]
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    metadata = {
        "protocol": "calibration-v1",
        "revision": revision,
        "locks": {
            name: sha256((root / name).read_bytes()).hexdigest()
            for name in ("uv.lock", "package-lock.json")
        },
    }
    if args.observed:
        study, csv = args.observed
        try:
            # A complete CSV export can span multiple 1 MiB imports.
            manifest = read_input(study, MAX_BYTES)
            data = read_input(csv, 4 * MAX_BYTES)
            uptime = read_input(args.uptime, MAX_BYTES) if args.uptime else None
            if args.require_preflight:
                reviewed = read_study_json(
                    read_input(args.require_preflight, MAX_BYTES)
                )
                current = observed(manifest, data, uptime=uptime, check_only=True)
                # JSON comparison distinguishes true from 1. Score the same in-memory bytes.
                if json.dumps(reviewed, sort_keys=True, allow_nan=False) != json.dumps(
                    {**metadata, **current}, sort_keys=True, allow_nan=False
                ):
                    parser.error(
                        "Preflight mismatch. Review inputs and revision before scoring."
                    )
            result = observed(manifest, data, uptime=uptime, check_only=args.check_only)
            if args.require_preflight:
                result["preflight_verified"] = True
        except BufferError:
            parser.error(
                "Input exceeds size limit (1 MiB manifest, preflight or uptime, 4 MiB calls CSV)"
            )
        except (
            RecursionError,
            ValueError,
            TypeError,
            OSError,
            OverflowError,
            ZoneInfoNotFoundError,
            CSVError,
        ):
            # Pydantic and timestamp parsing errors may embed private source values.
            parser.error(
                "Check study schema, timezone, coverage, uptime, dataset rows and archive digests or preflight"
            )
    else:
        result = benchmark(stress=args.stress)
    print(json.dumps({**metadata, **result}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

"""Seeded, paired policy evaluation on fresh isolated simulations."""

import json
import subprocess
from collections.abc import Callable
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from statistics import mean
from time import perf_counter_ns
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .benchmark_metrics import compare, summarize
from .config import Parking, Scenario, Settings
from .demand import generate
from .domain import Request
from .forecast import MINUTE_MS, LiveForecast, Scores
from .maintenance import Withdraw
from .parking import Decision
from .simulation import Simulation

PolicyName = Literal[
    "nearest",
    "fcfs",
    "collective",
    "look",
    "scan",
    "directional",
    "group",
    "lobby",
    "immediate",
    "fixed",
    "adaptive",
    "congestion",
    "horizon",
]
Seed = Annotated[int, Field(ge=0, le=2**32 - 1)]


class Manifest(Settings):
    version: Literal[1, 2, 3, 4, 5] = 1
    scenario: Scenario
    seeds: tuple[Seed, ...] = Field(
        default=(17, 42, 91), strict=False, min_length=1, max_length=20
    )
    policies: tuple[PolicyName, ...] = Field(
        default=("nearest", "group", "adaptive"),
        strict=False,
        min_length=2,
        max_length=13,
    )
    train_minutes: int = Field(default=0, ge=0)
    validation_minutes: int = Field(default=0, ge=0)
    starvation_ms: int = Field(default=60000, ge=1, le=86400000)
    withdrawal: Withdraw | None = None

    @model_validator(mode="after")
    def check(self):
        if len(set(self.seeds)) != len(self.seeds) or len(set(self.policies)) != len(
            self.policies
        ):
            raise ValueError("Choose distinct seeds and policies")
        s = self.scenario
        if s.learning.history or s.demand.mode == "manual":
            raise ValueError("Use seeded automatic or hybrid demand with a fresh model")
        if self.train_minutes + self.validation_minutes >= s.demand.minutes:
            raise ValueError("Leave at least one minute for testing")
        if self.withdrawal:
            w = self.withdrawal
            index = int(w.car_id[1:]) - 1
            if (
                index >= len(s.building.fleet)
                or not s.building.fleet[index].available
                or w.confirm_fault
            ):
                raise ValueError("Schedule withdrawal of an available car")
            if (w.start_ms or 0) >= s.demand.horizon_ms or (
                w.end_ms is not None
                and not (w.start_ms or 0) < w.end_ms <= s.demand.horizon_ms
            ):
                raise ValueError(
                    "Choose an ordered maintenance window inside demand hours"
                )
        if "adaptive" in self.policies or "congestion" in self.policies:
            Parking.model_validate({**s.parking.model_dump(), "policy": "adaptive"})
        return self


def digest(value) -> str:
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class TimedSimulation(Simulation):
    """Wall time is diagnostic and excluded from deterministic results."""

    def _dispatch(self):
        start = perf_counter_ns()
        super()._dispatch()
        self.latencies.append(perf_counter_ns() - start)


def trial(
    spec: Manifest,
    seed: int,
    policy: PolicyName,
    requests: tuple[Request, ...],
    withdrawal: Withdraw | None,
    timing: list | None,
    *,
    horizon_observer: Callable[[int, Decision], None] | None = None,
):
    s = spec.scenario
    shared = policy in ("collective", "look", "scan")
    dispatch = (
        "directional"
        if policy in ("look", "scan")
        else policy
        if policy in ("nearest", "directional", "fcfs")
        else "group"
    )
    building = s.building.model_copy(
        update={
            "cars": s.building.fleet,
            "policy": dispatch,
            "engine": "collective"
            if shared
            else "legacy"
            if policy in ("nearest", "directional", "fcfs")
            else s.building.engine,
            "sweep_to_terminal": policy == "scan",
        }
    )
    park = (
        "adaptive"
        if policy == "congestion"
        else "last"
        if policy
        in ("nearest", "directional", "group", "fcfs", "collective", "scan", "look")
        else policy
    )
    parking = s.parking.model_copy(update={"policy": park})
    sensors = s.sensors.model_copy(
        update={
            "enabled": s.sensors.enabled or "congestion" in spec.policies,
            "lobby": policy == "congestion",
        }
    )
    cutoff = (spec.train_minutes + spec.validation_minutes) * MINUTE_MS
    horizon = s.demand.horizon_ms
    if spec.version >= 5 and any(not 0 <= r.time_ms < horizon for r in requests):
        raise ValueError("Arrival outside the demand window")
    forecast = LiveForecast(
        building.floors, s.learning, s.demand.start(), category=building.category
    )
    sim = TimedSimulation(
        building=building,
        parking=parking,
        sensors=sensors,
        horizon_ms=horizon,
        forecast_factory=lambda: forecast,
        horizon_observer=horizon_observer,
    )
    sim.latencies = []
    if withdrawal:
        sim.maintain(withdrawal)
    for r in requests:
        sim.request(
            r.request_id,
            r.origin,
            r.destination,
            count=r.count,
            at_ms=r.time_ms,
            source=r.source,
            role=r.role,
            group=r.group,
            urgent=r.urgent,
            load_kg=r.load_kg,
        )
    trace = []
    minutes = []
    scores = Scores()
    squared = []
    # Capture the forecast before the first call of each minute.
    for minute in range(s.demand.minutes):
        at = minute * MINUTE_MS
        forecast.advance(at)
        prediction = forecast.predict()
        batch = sim.advance(at + MINUTE_MS - 1)
        trace.extend(batch)
        counts = tuple(forecast.pending)
        rate = prediction.calls_per_minute
        split = (
            "train"
            if minute < spec.train_minutes
            else "validation"
            if at < cutoff
            else "test"
        )
        if split == "test":
            scores.score(prediction, counts)
            if rate is not None:
                squared.append((rate - sum(counts)) ** 2)
        minutes.append(
            {
                "minute": minute,
                "split": split,
                "calls": sum(counts),
                "rate": rate,
                "status": prediction.status,
            }
        )
    trace.extend(sim.advance(horizon))
    trace.extend(sim.advance_until_idle(horizon + 86400000))
    if (
        sim.pending
        or sim.parking_pending
        or sim.sensor_pending
        or sim.maintenance_pending
    ):
        raise ValueError("Run exceeded its 24-hour drain allowance")
    actual = [
        (e.request_id, e.time_ms, e.origin, e.destination, e.count)
        for e in trace
        if e.kind == "arrival"
    ]
    if actual != [
        (r.request_id, r.time_ms, r.origin, r.destination, r.count) for r in requests
    ]:
        raise ValueError("Traffic mismatch")
    if timing is not None:
        timing.append(
            {
                "seed": seed,
                "policy": policy,
                "maintenance": bool(withdrawal),
                "dispatches": len(sim.latencies),
                "mean_dispatch_us": mean(sim.latencies) / 1000
                if sim.latencies
                else None,
            }
        )
    result = summarize(
        building,
        requests,
        tuple(trace),
        cutoff,
        sim.now,
        spec.starvation_ms,
        observation_end=horizon if spec.version >= 2 else None,
        portion_reasons=spec.version >= 3,
        extended=spec.version >= 5,
    )
    if spec.version >= 4:
        # Report the settings actually supplied to this simulation, after overrides.
        result["effective"] = {
            "dispatch": building.policy,
            "engine": building.engine,
            "sweep_to_terminal": building.sweep_to_terminal,
            "parking": parking.policy,
            "sensors": sensors.enabled,
            "lobby": sensors.lobby,
        }
    result["metrics"].update(
        forecast_mae=scores.summary()["mae"],
        forecast_rmse=mean(squared) ** 0.5 if squared else None,
        log_loss=scores.summary()["log_loss"],
        calibration=scores.summary()["calibration_error"],
        forecast_minutes=scores.minutes,
    )
    return dict(
        seed=seed,
        policy=policy,
        traffic=digest([asdict(r) for r in requests]),
        events=digest([asdict(e) for e in trace]),
        end_ms=sim.now,
        minutes=minutes,
        **result,
    )


def run(spec: Manifest, timing: list | None = None) -> dict:
    s = spec.scenario
    runs = []
    healthy = []
    reference_timing = []
    for seed in spec.seeds:
        demand = s.demand.model_copy(update={"seed": seed})
        requests = generate(s.model_copy(update={"demand": demand}))
        for policy in spec.policies:
            runs.append(trial(spec, seed, policy, requests, spec.withdrawal, timing))
        if spec.withdrawal:
            healthy.append(
                trial(spec, seed, spec.policies[-1], requests, None, reference_timing)
            )
    if timing is not None:
        timing.extend(reference_timing)
    last = [r for r in runs if r["policy"] == spec.policies[-1]]
    baseline = [r for r in runs if r["policy"] == spec.policies[0]]
    comparisons = []
    for policy in spec.policies[1:]:
        contender = [r for r in runs if r["policy"] == policy]
        comparison = {
            "policy": policy,
            **compare(baseline, contender, legacy_starvation=spec.version < 5),
        }
        if spec.version >= 4:
            # Settings are constant across seeds within a policy.
            comparison["changed"] = [
                key
                for key, value in baseline[0]["effective"].items()
                if contender[0]["effective"][key] != value
            ]
        comparisons.append(comparison)
    root = Path(__file__).resolve().parents[1]
    return {
        "manifest": spec.model_dump(mode="json"),
        "locks": {
            name: sha256((root / name).read_bytes()).hexdigest()
            for name in ("uv.lock", "package-lock.json")
        },
        "runs": runs,
        "healthy": healthy,
        "maintenance_effect": compare(healthy, last, legacy_starvation=spec.version < 5)
        if healthy
        else None,
        "comparisons": comparisons,
    }


def report(spec: Manifest) -> dict:
    timing = []
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).parent,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = None
    return {"revision": revision, **run(spec, timing), "timing": timing}


if __name__ == "__main__":
    import argparse
    import sys

    from .profiles import preset

    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--preset")
    source.add_argument("--stdin", action="store_true")
    source.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    if args.stdin:
        study = Manifest.model_validate_json(sys.stdin.buffer.read())
    elif args.manifest:
        data = json.loads(args.manifest.read_text())
        study = Manifest.model_validate(data.get("manifest", data))
    else:
        study = Manifest(
            version=5,
            scenario=preset(args.preset),
            train_minutes=5,
            validation_minutes=5,
        )
    print(json.dumps(report(study), allow_nan=False))

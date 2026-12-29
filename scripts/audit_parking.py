"""Paired shared-car parking diagnostics on frozen research and office inputs."""

import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from floorcast.benchmark_metrics import compare, interval
from floorcast.benchmarks import Manifest, trial
from floorcast.demand import generate
from floorcast.forecast import MINUTE_MS
from floorcast.parking import Decision
from scripts.validate_research import studies


def worst_origin_ms(run: dict) -> float | None:
    """Largest passenger-weighted mean wait among origins with served riders."""
    waits = defaultdict(list)
    for call in run["calls"]:
        for portion in call.get("portions", ()):
            waits[call["origin"]].extend([portion["wait_ms"]] * portion["count"])
    return max(map(mean, waits.values()), default=None)


def audit(spec: Manifest) -> dict:
    # Policy membership controls sensor overrides in trial. Freeze it before replay.
    spec = spec.model_copy(update={"policies": ("collective", "horizon")})
    scenario = spec.scenario
    if scenario.building.engine != "collective":
        raise ValueError("Shared cabin service required for both policies")
    cutoff = (spec.train_minutes + spec.validation_minutes) * MINUTE_MS
    baseline, contender, rows = [], [], []
    totals = Counter()
    for seed in spec.seeds:
        demand = scenario.demand.model_copy(update={"seed": seed})
        calls = generate(scenario.model_copy(update={"demand": demand}))
        decisions: list[tuple[int, Decision]] = []

        def observe(at: int, decision: Decision, log=decisions) -> None:
            log.append((at, decision))

        a = trial(spec, seed, "collective", calls, spec.withdrawal, None)
        b = trial(
            spec,
            seed,
            "horizon",
            calls,
            spec.withdrawal,
            None,
            horizon_observer=observe,
        )
        gates = Counter(d.gate for at, d in decisions if at >= cutoff)
        if gates["move"] != b["metrics"]["parking_moves"]:
            raise ValueError("Parking events disagree with the planner")
        gates["timer_or_move_cancellations"] = sum(
            p["reason"] == "Passenger service takes priority" for p in b["parking"]
        )
        totals.update(gates)
        baseline.append(a)
        contender.append(b)
        rows.append(
            {
                "seed": seed,
                "traffic": a["traffic"],
                "gates": dict(gates),
                "policies": {
                    r["policy"]: {
                        "events": r["events"],
                        "metrics": r["metrics"],
                        "worst_origin_ms": worst_origin_ms(r),
                    }
                    for r in (a, b)
                },
            }
        )
    differences = compare(baseline, contender)
    # Do not compare floor fairness across different served populations.
    gaps = []
    for row in rows:
        a = row["policies"]["collective"]
        b = row["policies"]["horizon"]
        if a["metrics"]["unserved_people"] == b["metrics"][
            "unserved_people"
        ] == 0 and None not in (a["worst_origin_ms"], b["worst_origin_ms"]):
            gaps.append(b["worst_origin_ms"] - a["worst_origin_ms"])
    differences["worst_origin_ms"] = interval(gaps)
    return {
        "manifest": spec.model_dump(mode="json"),
        "totals": dict(totals),
        "horizon_minus_collective": differences,
        "runs": rows,
    }


def inputs():
    yield from studies()
    path = Path(__file__).resolve().parents[1] / "docs/studies/fleet-office.json"
    office = Manifest.model_validate_json(path.read_text())
    yield "office", office
    parking = office.scenario.parking.model_copy(update={"idle_seconds": 180})
    yield (
        "office_180",
        office.model_copy(
            update={"scenario": office.scenario.model_copy(update={"parking": parking})}
        ),
    )


if __name__ == "__main__":
    print(
        json.dumps(
            {name: audit(spec) for name, spec in inputs()}, indent=2, allow_nan=False
        )
    )

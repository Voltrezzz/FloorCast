"""Offline summaries. No evaluation records are passed to the controller."""

import json
from collections import defaultdict
from math import ceil, sqrt
from statistics import mean, median, stdev

from .config import Building
from .domain import Event, Request, State
from .forecast import MINUTE_MS


def average(values):
    return mean(values) if values else None


# Two-sided Student t quantiles at 97.5%, df 1–19. Manifests cap seeds at twenty.
T_CRITICAL = (
    12.7062,
    4.30265,
    3.18245,
    2.77645,
    2.57058,
    2.44691,
    2.36462,
    2.306,
    2.26216,
    2.22814,
    2.20099,
    2.17881,
    2.16037,
    2.14479,
    2.13145,
    2.11991,
    2.10982,
    2.10092,
    2.09302,
)


def interval(deltas: list[float]) -> dict:
    n = len(deltas)
    center = average(deltas)
    limits = None
    if n > 1:
        half = T_CRITICAL[n - 2] * stdev(deltas) / sqrt(n)
        limits = [center - half, center + half]
    return {"pairs": n, "delta": center, "ci95": limits}


def worst_origin_wait(calls: list[dict]) -> float | None:
    """Worst passenger-weighted mean among origins with completed service."""
    waits = defaultdict(list)
    for call in calls:
        for part in call.get("portions", (call,)):
            if part["wait_ms"] is not None:
                waits[call["origin"]].extend([part["wait_ms"]] * part["count"])
    return max(map(mean, waits.values()), default=None)


def compare(
    baseline: list[dict], contender: list[dict], *, legacy_starvation: bool = False
) -> dict:
    differences = defaultdict(list)
    for a, b in zip(baseline, contender, strict=True):
        if (a["traffic"], a["seed"]) != (b["traffic"], b["seed"]):
            raise ValueError("Unpaired experiment inputs")
        same_service = {
            (r["id"], r.get("unserved_people", r["count"]))
            for r in a["calls"]
            if r["unserved"]
        } == {
            (r["id"], r.get("unserved_people", r["count"]))
            for r in b["calls"]
            if r["unserved"]
        }
        extra = ()
        if "occupied_floors" in a["metrics"]:
            extra = (
                "journey_ms",
                "worst_origin_ms",
                "occupied_floors",
                "waiting_at_cutoff",
                "onboard_at_cutoff",
                "forecast_mae",
                "forecast_rmse",
            )
        for key in (
            *extra,
            "wait_ms",
            "p95_ms",
            "empty_floors",
            "unserved_people",
            "energy_proxy",
            "throughput",
            "window_throughput",
            "unresolved_at_cutoff",
            "starvation",
        ):
            if not same_service and (
                key in ("wait_ms", "p95_ms", "journey_ms", "worst_origin_ms")
                or (
                    key == "starvation"
                    and not legacy_starvation
                    and "window_throughput" in a["metrics"]
                )
            ):
                differences.setdefault(key, [])
                continue
            if key == "starvation" and "window_throughput" not in a["metrics"]:
                continue
            if key not in a["metrics"] or key not in b["metrics"]:
                continue
            x, y = a["metrics"][key], b["metrics"][key]
            differences[key].extend([] if x is None or y is None else [y - x])
    return {key: interval(values) for key, values in differences.items()}


def _imbalance(event: Event) -> ValueError:
    return ValueError(
        f"Passenger balance mismatch for {event.request_id} at event {event.seq}"
    )


def summarize(
    building: Building,
    requests: tuple[Request, ...],
    events: tuple[Event, ...],
    cutoff: int,
    end: int,
    starvation_ms: int,
    observation_end: int | None = None,
    *,
    portion_reasons: bool = True,
    extended: bool = False,
) -> dict:
    """Report a test arrival cohort through drain and resources during the test clock."""
    calls = {
        r.request_id: {
            "id": r.request_id,
            "time_ms": r.time_ms,
            "origin": r.origin,
            "destination": r.destination,
            "role": r.role,
            "urgent": r.urgent,
            "count": r.count,
            "car": None,
            "group": r.group,
            "reason": None,
            "wait_ms": None,
            "ride_ms": None,
            "exited_ms": None,
            "unserved": False,
        }
        for r in requests
    }
    profiles = {f"E{i}": car for i, car in enumerate(building.fleet, 1)}
    busy = defaultdict(int)
    occupied = defaultdict(int)
    offline = defaultdict(int)
    starts = {}
    down = {k: 0 for k, c in profiles.items() if not c.available}
    travel = defaultdict(int)
    queues = defaultdict(int)
    peak = defaultdict(int)
    parking = []
    errors = []
    shared = building.engine == "collective"
    portions = defaultdict(list)
    rejected = defaultdict(int)
    # Reconstruct transfers from the trace independently of dispatcher state.
    requested_groups = {r.request_id: r.group for r in requests}
    waiting = {}
    loads = defaultdict(int)
    boarded = {}
    empty = moves = stops = 0
    started = False
    complete_in_window = resolved_in_window = onboard = 0
    for e in events:
        key = e.car_id or "E1"
        t = e.time_ms
        if not started and t >= cutoff:
            peak.update(queues)
            started = True
        row = calls.get(e.request_id)
        if shared and e.kind in {"arrival", "boarded", "unserved", "exited"}:
            rid = e.request_id
            if not row or e.count <= 0:
                raise _imbalance(e)
            if e.kind == "arrival":
                if rid in waiting or e.count != row["count"] or t != row["time_ms"]:
                    raise _imbalance(e)
                waiting[rid] = e.count
            elif e.kind in {"boarded", "unserved"}:
                if waiting.get(rid, 0) < e.count:
                    raise _imbalance(e)
                waiting[rid] -= e.count
            if e.kind in {"boarded", "exited"}:
                entering = e.kind == "boarded"
                floor = row["origin" if entering else "destination"]
                if (
                    key not in profiles
                    or e.car.floor != floor
                    or e.car.state != State.OPEN
                    or not e.car.available
                    or (
                        entering
                        and (t < row["time_ms"] or e.wait_ms != t - row["time_ms"])
                    )
                    or (not entering and (e.ride_ms is None or e.ride_ms < 0))
                ):
                    raise _imbalance(e)
                loads[key] += e.count if entering else -e.count
                if (
                    loads[key] != e.car.occupancy
                    or not 0 <= loads[key] <= profiles[key].capacity
                ):
                    raise _imbalance(e)
        if row:
            floor = row["origin"]
            if e.kind == "arrival":
                queues[floor] += e.count
            if e.kind in ("boarded", "unserved"):
                queues[floor] -= e.count
            if t >= cutoff:
                peak[floor] = max(peak[floor], queues[floor])
            if (
                observation_end is not None
                and row["time_ms"] >= cutoff
                and t <= observation_end
            ):
                if e.kind == "boarded":
                    onboard += e.count
                if e.kind == "exited":
                    onboard -= e.count
                    complete_in_window += e.count
                if e.kind in ("exited", "unserved"):
                    resolved_in_window += e.count
            if e.kind == "assigned":
                if key not in profiles:
                    raise _imbalance(e)
                row.update(
                    car=key,
                    group=profiles[key].group,
                    reason=e.reason or "First come, first served",
                )
                if shared:
                    starts.setdefault(key, t)
                else:
                    starts[key] = t
            elif e.kind == "unserved":
                row.update(unserved=True, reason=e.reason, car=None)
                if shared and portion_reasons:
                    row["group"] = requested_groups[e.request_id]
                rejected[e.request_id] += e.count
            elif e.kind == "boarded":
                row["wait_ms"] = e.wait_ms
                if shared:
                    # A residual party may be reassigned before this car arrives.
                    token = (e.request_id, key, t)
                    if token in boarded or row["car"] != key:
                        raise _imbalance(e)
                    boarded[token] = (e.count, e.wait_ms, row["reason"])
            elif e.kind == "exited":
                row.update(ride_ms=e.ride_ms, exited_ms=t)
                if shared:
                    transfer = boarded.pop((e.request_id, key, t - e.ride_ms), None)
                    if transfer is None or transfer[0] != e.count:
                        raise _imbalance(e)
                    _, wait, reason = transfer
                    portions[e.request_id].append(
                        {
                            "car": key,
                            "group": profiles[key].group,
                            "count": e.count,
                            "wait_ms": wait,
                            **({"reason": reason} if portion_reasons else {}),
                            "ride_ms": e.ride_ms,
                        }
                    )
                occupied[key] += max(0, t - max(cutoff, t - e.ride_ms)) * e.count
            elif e.kind == "idle":
                busy[key] += max(0, t - max(starts.pop(key), cutoff))
        if e.kind == "maintenance_started":
            down[key] = t
        elif e.kind == "maintenance_ended":
            offline[key] += max(0, t - max(cutoff, down.pop(key)))
        if e.kind == "sensor_sample":
            packet = json.loads(e.reason)
            if "estimate" in packet and packet["sample_ms"] >= cutoff:
                value = packet["estimate"]["riders"]
                if value is not None:
                    errors.append(abs(value - e.car.occupancy))
        if t < cutoff:
            continue
        if e.kind in ("departed", "parking_departed"):
            distance = abs(e.car.target - e.car.floor)
            travel[key] += distance
            if not e.car.occupancy:
                empty += distance
        if e.kind == "opening":
            stops += 1
        if e.kind in ("parking_started", "parking_decision", "parking_cancelled"):
            moves += int(e.kind == "parking_started")
            parking.append({"time_ms": t, "car": key, "reason": e.reason})
    if shared and (boarded or any(waiting.values()) or len(waiting) != len(requests)):
        raise ValueError("Drain incomplete")
    for key, t in down.items():
        offline[key] += end - max(cutoff, t)
    cohort = [r for r in calls.values() if r["time_ms"] >= cutoff]
    waits = []
    rides = []
    group_waits = defaultdict(list)
    for r in cohort:
        if shared:
            served = portions[r["id"]]
            r["portions"] = served
            r["unserved_people"] = rejected[r["id"]]
            if sum(p["count"] for p in served) + r["unserved_people"] != r["count"]:
                raise ValueError("Drain incomplete")
            for p in served:
                waits.extend([p["wait_ms"]] * p["count"])
                rides.extend([p["ride_ms"]] * p["count"])
                group_waits[p["group"]].extend([p["wait_ms"]] * p["count"])
            r["wait_ms"] = average(
                [p["wait_ms"] for p in served for _ in range(p["count"])]
            )
            r["ride_ms"] = average(
                [p["ride_ms"] for p in served for _ in range(p["count"])]
            )
            continue
        if r["unserved"]:
            continue
        if r["exited_ms"] is None:
            raise ValueError("Drain incomplete")
        waits.extend([r["wait_ms"]] * r["count"])
        rides.extend([r["ride_ms"]] * r["count"])
        group_waits[r["group"]].extend([r["wait_ms"]] * r["count"])
    waits.sort()
    duration = end - cutoff
    car_stats = {
        k: {
            "utilization": busy[k] / duration,
            "rider_utilization": occupied[k] / (duration * p.capacity),
            "downtime_ms": offline[k],
            "travel_floors": travel[k],
        }
        for k, p in profiles.items()
    }
    metrics = {
        "arrived": sum(r["count"] for r in cohort),
        "served": len(waits),
        "unserved": sum(r["unserved"] for r in cohort),
        "unserved_people": sum(rejected[r["id"]] for r in cohort),
        "wait_ms": average(waits),
        "median_ms": median(waits) if waits else None,
        "p95_ms": waits[ceil(0.95 * len(waits)) - 1] if waits else None,
        "max_ms": max(waits, default=None),
        "ride_ms": average(rides),
        "journey_ms": (sum(waits) + sum(rides)) / len(waits) if waits else None,
        "worst_group_ms": max((mean(v) for v in group_waits.values()), default=None),
        "starvation": sum(w >= starvation_ms for w in waits),
        "throughput": len(waits) * 60 * MINUTE_MS / duration,
        "empty_floors": empty,
        "parking_moves": moves,
        "parking_per_hour": moves * 60 * MINUTE_MS / duration,
        "stops": stops,
        # Illustrative stop penalty in equivalent floors, deliberately uncalibrated.
        "energy_proxy": sum(travel.values()) + 0.25 * stops,
        "sensor_mae": average(errors),
        "sensor_samples": len(errors),
        "downtime_ms": sum(offline.values()),
    }
    if observation_end is not None:
        metrics.update(
            window_throughput=complete_in_window
            * 60
            * MINUTE_MS
            / (observation_end - cutoff),
            unresolved_at_cutoff=metrics["arrived"] - resolved_in_window,
        )
    if extended:
        if (
            observation_end is None
            or not 0 <= onboard <= metrics["unresolved_at_cutoff"]
        ):
            raise ValueError("Invalid cutoff balance")
        metrics.update(
            occupied_floors=sum(travel.values()) - empty,
            worst_origin_ms=worst_origin_wait(cohort),
            onboard_at_cutoff=onboard,
            waiting_at_cutoff=metrics["unresolved_at_cutoff"] - onboard,
        )
    return {
        "metrics": metrics,
        "calls": cohort,
        "cars": car_stats,
        "peak_queue": {str(k): v for k, v in peak.items()},
        "parking": parking,
    }

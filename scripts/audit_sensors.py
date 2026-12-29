"""Score delayed virtual observations against state at acquisition, offline only."""

import json
from collections import Counter, deque
from statistics import mean

from floorcast.config import Building, Elevator, Sensors
from floorcast.simulation import Simulation


def audit(settings: Sensors, cycles: int = 50) -> dict:
    sim = Simulation(
        building=Building(engine="collective", cars=(Elevator(capacity=6),)),
        sensors=settings,
    )
    if not settings.enabled or cycles < 1:
        raise ValueError("Enable sensors and choose at least one cycle")
    for i in range(cycles):
        start = 30000 * i
        sim.request(f"a{i}", 0, 2, count=2, load_kg=130, at_ms=start)
        sim.request(f"b{i}", 0, 1, count=2, load_kg=180, at_ms=start)
        sim.request(f"c{i}", 1, 2, count=1, load_kg=75, at_ms=start + 500)

    # Fixed delivery delay preserves acquisition order, including same-time transfers.
    waiting = Counter()
    queue_samples = deque()
    errors = {key: [] for key in ("counter", "weight", "depth", "fusion", "queue")}
    delivered = 0
    for event in sim.advance_until_idle(cycles * 30000 + settings.delay_ms):
        if event.kind in ("arrival", "boarded"):
            floor = event.origin if event.kind == "arrival" else event.car.floor
            waiting[floor] += event.count if event.kind == "arrival" else -event.count
            queue_samples.append((event.time_ms, floor, waiting[floor]))
        if event.kind == "exited":
            delivered += event.count
        if event.kind != "sensor_sample":
            continue
        packet = json.loads(event.reason)
        if event.time_ms != packet["sample_ms"] + settings.delay_ms:
            raise ValueError("Unexpected sensor delivery time")
        if "lobby" in packet:
            at, floor, actual = queue_samples.popleft()
            row = packet["lobby"]
            if (at, floor) != (packet["sample_ms"], row["floor"]):
                raise ValueError("Queue sample out of sequence")
            value = row["waiting"]
            errors["queue"].append(None if value is None else abs(value - actual))
        if "estimate" in packet:
            estimate = packet["estimate"]
            for key, value in {
                "counter": estimate["counter"],
                "weight": estimate["weight"],
                "depth": packet["reading"]["depth"],
                "fusion": estimate["riders"],
            }.items():
                errors[key].append(
                    None if value is None else abs(round(value) - event.car.occupancy)
                )
    if queue_samples or sim.pending or sim.sensor_pending or delivered != 5 * cycles:
        raise ValueError("Incomplete trial")
    result = {}
    for key, samples in errors.items():
        observed = [v for v in samples if v is not None]
        result[key] = {
            "samples": len(samples),
            "available": len(observed),
            "mae": mean(observed) if observed else None,
        }
    return {
        "settings": settings.model_dump(),
        "cycles": cycles,
        "served": delivered,
        "scores": result,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            [
                audit(Sensors(enabled=True, seed=seed, outage=outage, delay_ms=2500))
                for seed in (17, 42, 91)
                for outage in (0, 0.2, 1)
            ],
            indent=2,
            allow_nan=False,
        )
    )

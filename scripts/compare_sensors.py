"""Paired anonymous cabin observations with ground truth confined to scoring."""

import json
from random import Random
from statistics import mean

from floorcast.config import Sensors
from floorcast.sensors import Fusion, Instruments


def compare(seed: int, cargo: int) -> dict:
    settings = Sensors(enabled=True, seed=seed, cargo_kg=cargo)
    meter = Instruments(settings)
    fusion = Fusion(8, settings)
    rng = Random(seed)
    errors = {"counter": [], "weight": [], "hybrid": []}
    for _ in range(200):
        count = rng.randint(1, 8)
        for entering, leaving, actual in ((count, 0, count), (0, count, 0)):
            result = fusion.update(meter.cabin(entering, leaving, actual, None))
            for name, value in zip(
                errors, (result.counter, result.weight, result.riders), strict=True
            ):
                assert value is not None
                errors[name].append(abs(round(value) - actual))
    return {
        "seed": seed,
        "cargo_kg": cargo,
        "samples": 400,
        "mae": {k: mean(v) for k, v in errors.items()},
    }


if __name__ == "__main__":
    print(
        json.dumps(
            [compare(seed, cargo) for seed in (17, 42, 91) for cargo in (0, 90)],
            indent=2,
        )
    )

"""Synthetic validation only. Select the uncertainty scale by Brier score."""

import json
from math import sqrt
from random import Random

from floorcast.parking import arrival_chance

SEED = 48017
SCALES = (0.5, 1.0, 2.0)


def validate() -> dict:
    # Independent one-minute observations from a Gamma-Poisson predictive model.
    rng = Random(SEED)
    losses = dict.fromkeys(SCALES, 0.0)
    n = 0
    for mean in (0.1, 0.3, 0.6, 1.0, 1.5, 3.0):
        for exposure in (1, 5, 30, 120):
            for _ in range(2000):
                rate = rng.gammavariate(mean * exposure, 1 / exposure)
                observed = rng.expovariate(rate) < 1
                for scale in SCALES:
                    chance = arrival_chance(
                        mean, sqrt(mean * (1 + 1 / exposure)), scale
                    )
                    losses[scale] += (observed - chance) ** 2
                n += 1
    return {
        "seed": SEED,
        "minutes": n,
        "brier": {str(k): v / n for k, v in losses.items()},
        "selected": min(losses, key=losses.get),
    }


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))

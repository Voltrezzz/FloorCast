"""Walk-forward pickup-count diagnostics with distinct validation and test seeds."""

import json
from collections import defaultdict
from datetime import timedelta
from math import sqrt

from floorcast.demand import generate
from floorcast.forecast import MINUTE_MS, LiveForecast
from scripts.validate_research import studies

HORIZONS = (1, 5, 15)
VALIDATION_SEEDS = range(61101, 61106)


def counts(scenario, seed, start):
    inputs = scenario.demand.model_copy(
        update={"seed": seed, "starts_at": start.isoformat(timespec="minutes")}
    )
    minutes = [[] for _ in range(inputs.minutes)]
    for request in generate(scenario.model_copy(update={"demand": inputs})):
        minutes[request.time_ms // MINUTE_MS].append(request)
    return minutes


def score(scenario, seeds):
    errors = defaultdict(list)
    start = scenario.demand.start()
    for seed in seeds:
        weekly = [0.0] * scenario.demand.minutes
        for week in range(1, 5):
            prior = counts(
                scenario, seed + 100_000 * week, start - timedelta(weeks=week)
            )
            for index, row in enumerate(prior):
                weekly[index] += len(row) / 4
        observed = counts(scenario, seed, start)
        model = LiveForecast(
            scenario.building.floors,
            scenario.learning,
            start,
            category=scenario.building.category,
        )
        recent = 0.0
        for minute, calls in enumerate(observed):
            model.advance(minute * MINUTE_MS)
            if 30 <= minute <= len(weekly) - 15:
                rates = [
                    model.model.predict(
                        model.minute + timedelta(minutes=i)
                    ).calls_per_minute
                    or 0
                    for i in range(15)
                ]
                for span in HORIZONS:
                    actual = sum(map(len, observed[minute : minute + span]))
                    errors["floorcast", span].append(sum(rates[:span]) - actual)
                    errors["weekly", span].append(
                        sum(weekly[minute : minute + span]) - actual
                    )
                    errors["ewma", span].append(recent * span - actual)
            for call in calls:
                model.call(call.time_ms, call.origin)
            recent = 0.15 * len(calls) + 0.85 * recent
    return {
        f"{name}/{span}": {
            "mae": sum(map(abs, values)) / len(values),
            "rmse": sqrt(sum(x * x for x in values) / len(values)),
            "mean_error": sum(values) / len(values),
        }
        for (name, span), values in errors.items()
    }


if __name__ == "__main__":
    results = {}
    for name, spec in studies():
        validation = score(spec.scenario, VALIDATION_SEEDS)
        # Select separately by horizon using validation MAE only.
        winner = {
            str(span): min(
                ("floorcast", "weekly", "ewma"),
                key=lambda m: validation[f"{m}/{span}"]["mae"],
            )
            for span in HORIZONS
        }
        results[name] = {
            "validation": validation,
            "validation_winner": winner,
            "test": score(spec.scenario, spec.seeds),
        }
    print(json.dumps(results, indent=2))

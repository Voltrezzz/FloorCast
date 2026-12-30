"""Offline rolling-origin forecasts on the fully monitored synthetic office."""

import csv
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_poisson_deviance
from threadpoolctl import threadpool_limits

from floorcast.config import Learning, Scenario
from floorcast.learning import MINUTE, DemandModel

DATA = Path(__file__).resolve().parents[1] / "data"
START = datetime.fromisoformat("2026-01-05T00:00:00+05:30")
DAY = 288  # Five-minute intervals
WEEK = DAY * 7
FLOORS = 10
HOLIDAYS = ("2026-01-26", "2026-03-04", "2026-03-19")
TRAIN, VALID, END = 8 * WEEK, 10 * WEEK, 12 * WEEK


def read_minutes(path: Path) -> np.ndarray:
    counts = np.zeros((END * 5, FLOORS), dtype=np.int32)
    seen = set()
    with path.open() as stream:
        for row in csv.DictReader(stream):
            at = datetime.fromisoformat(row["timestamp"])
            floor = int(row["origin"])
            key = row["event_id"]
            if at.utcoffset() != START.utcoffset() or not key or key in seen:
                raise ValueError("Expected unique calls in the local +05:30 calendar")
            minute = (at - START) // MINUTE
            if not (0 <= floor < FLOORS and 0 <= minute < len(counts)):
                raise ValueError("Call outside study bounds")
            seen.add(key)
            counts[minute, floor] += 1
    return counts


def issues(start: int, stop: int) -> np.ndarray:
    """All forecast origins with three complete labels inside this split."""
    return np.arange(start, stop - 2)


def targets(t: np.ndarray) -> np.ndarray:
    return t[:, None] + np.arange(3)


def features(bins: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Rows ordered by issue, lead, floor. No current-bin observations."""
    if not len(t) or t.min() < 0 or t.max() > len(bins):
        raise ValueError("Missing observation history")
    target = targets(t)
    days = target // DAY
    holidays = [
        (datetime.fromisoformat(d).date() - START.date()).days for d in HOLIDAYS
    ]
    columns = [
        np.arange(FLOORS),
        (target % DAY)[..., None],
        (days % 7)[..., None],
        np.isin(days, holidays)[..., None],
        np.arange(3)[:, None],
    ]
    # A live issue needs at most twelve bins of prefix sums, even in week 12.
    start = max(0, int(t.min()) - 12)
    prefix = np.vstack((np.zeros(FLOORS), bins[start : t.max()].cumsum(axis=0)))
    for width in (1, 3, 12):
        recent = prefix[t - start] - prefix[np.maximum(t - width, 0) - start]
        recent[t < width] = np.nan
        columns.append(recent[:, None, :])
    for lag in (DAY, WEEK):
        index = target - lag
        previous = np.full((*target.shape, FLOORS), np.nan)
        previous[index >= 0] = bins[index[index >= 0]]
        columns.append(previous)
    return np.stack(np.broadcast_arrays(*columns), axis=-1).reshape(-1, len(columns))


def fit(bins: np.ndarray) -> HistGradientBoostingRegressor:
    train, valid = issues(0, TRAIN), issues(TRAIN, VALID)
    x = features(bins, train)
    y = bins[targets(train)].ravel()
    xv = features(bins, valid)
    yv = bins[targets(valid)].ravel()
    best, loss = None, np.inf
    for leaves in (15, 31):
        model = HistGradientBoostingRegressor(
            loss="poisson",
            max_leaf_nodes=leaves,
            early_stopping=False,
            random_state=42,
            categorical_features=[0, 2, 3],
        ).fit(x, y)
        with np.errstate(over="ignore"):
            prediction = model.predict(xv)
        if not np.isfinite(prediction).all() or (prediction <= 0).any():
            print(f"Validation leaves={leaves} rejected invalid Poisson means")
            continue
        score = mean_poisson_deviance(yv, prediction)
        print(f"Validation leaves={leaves} Poisson deviance={score:.6f}")
        if score < loss:
            best, loss = model, score
    if best is None:
        raise ValueError("No finite validation score")
    return best


def simple(bins: np.ndarray, t: np.ndarray) -> dict[str, np.ndarray]:
    if t.min() < TRAIN:
        raise ValueError("Uniform baseline requires completed training")
    shape = (len(t), 3, FLOORS)
    recent = bins[t[:, None] - np.arange(1, 7)].mean(axis=1)
    # Cumulative average by local weekday and time, ending one week ago.
    weeks = bins.reshape(-1, WEEK, FLOORS)
    history = weeks.cumsum(axis=0).reshape(bins.shape)
    idx = targets(t)
    return {
        "uniform": np.full(shape, bins[:TRAIN].mean()),
        "recent": np.broadcast_to(recent[:, None], shape),
        "weekly": history[idx - WEEK] / (idx // WEEK)[..., None],
    }


def online(minutes: np.ndarray, t: np.ndarray) -> dict[str, np.ndarray]:
    if np.any(t[1:] < t[:-1]) or np.any(t < 0) or np.any(t > len(minutes) // 5):
        raise ValueError("Expected chronological issues within observed history")
    building = Scenario.model_validate_json(
        (DATA / "office.json").read_bytes()
    ).building
    models = {
        version: DemandModel(
            building.floors, Learning(version=version), category=building.category
        )
        for version in ("demand-v1", "demand-v2")
    }
    result = {key: np.empty((len(t), 3, FLOORS)) for key in models}
    cursor = 0
    start = START.replace(tzinfo=None)
    for i, issue in enumerate(t):
        while cursor < issue * 5:
            counts = tuple(minutes[cursor].tolist())
            for model in models.values():
                model.update(start + cursor * MINUTE, counts)
            cursor += 1
        for key, model in models.items():
            for lead in range(3):
                forecast = model.predict(start + (cursor + lead * 5) * MINUTE)
                rate = forecast.calls_per_minute or 0
                result[key][i, lead] = [
                    5 * rate * (f.probability or 0) for f in forecast.floors
                ]
    return result


def metrics(actual: np.ndarray, prediction: np.ndarray) -> tuple[float, float, float]:
    error = prediction - actual
    # Expected hit under uniform tie breaking, any true co-leader counts.
    top = prediction == prediction.max(axis=-1, keepdims=True)
    leaders = actual == actual.max(axis=-1, keepdims=True)
    hits = (top & leaders).sum(axis=-1) / top.sum(axis=-1)
    active = actual.sum(axis=-1) > 0
    return np.abs(error).mean(), np.sqrt(np.square(error).mean()), hits[active].mean()


def main() -> None:
    minutes = read_minutes(DATA / "calls.csv")
    bins = minutes.reshape(-1, 5, FLOORS).sum(axis=1)
    with threadpool_limits(limits=2):
        model = fit(bins[:VALID])
        print(f"Selected leaves={model.max_leaf_nodes}")
        t = np.concatenate(
            [issues(start, start + WEEK) for start in (VALID, VALID + WEEK)]
        )
        actual = bins[targets(t)]
        forecasts = simple(bins, t) | online(minutes, t)
        forecasts["boosted"] = model.predict(features(bins, t)).reshape(actual.shape)
    print("week model MAE RMSE top-hit active-issue-lead-pairs")
    for week, mask in ((11, t < VALID + WEEK), (12, t >= VALID + WEEK)):
        y = actual[mask]
        for name, values in forecasts.items():
            mae, rmse, hit = metrics(y, values[mask])
            print(
                week,
                name,
                f"{mae:.6f} {rmse:.6f} {hit:.2%}",
                (y.sum(axis=-1) > 0).sum(),
            )


if __name__ == "__main__":
    main()

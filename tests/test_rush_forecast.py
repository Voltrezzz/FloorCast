import numpy as np
import pytest

from scripts import rush_forecast as r


def test_split_labels_are_contained():
    for start, end in [
        (0, r.TRAIN),
        (r.TRAIN, r.VALID),
        (r.VALID, r.END - r.WEEK),
        (r.END - r.WEEK, r.END),
    ]:
        y = r.targets(r.issues(start, end))
        assert y.min() == start and y.max() == end - 1
        assert y.shape == (end - start - 2, 3)


def test_lags_are_relative_to_issue_and_calendar_relative_to_target():
    issue = 21 * r.DAY - 1  # Sunday before January 26
    bins = np.zeros((issue, 10))
    bins[issue - 12 :, 5] = 1
    bins[issue - r.DAY : issue - r.DAY + 3, 5] = [2, 3, 4]
    bins[issue - r.WEEK : issue - r.WEEK + 3, 5] = [6, 7, 8]
    rows = r.features(bins, np.array([issue])).reshape(3, 10, -1)
    np.testing.assert_array_equal(
        rows[:, 5],
        [
            [5, 287, 6, 0, 0, 1, 3, 12, 2, 6],
            [5, 0, 0, 1, 1, 1, 3, 12, 3, 7],
            [5, 1, 0, 1, 2, 1, 3, 12, 4, 8],
        ],
    )
    assert np.isnan(r.features(bins, np.array([0]))[:, 5:]).all()


def test_future_perturbation_cannot_change_features_or_baselines():
    t = np.array([r.VALID])
    bins = np.zeros((r.END, 10))
    bins[r.VALID - 6, 2] = 6
    bins[r.VALID - r.WEEK + 2, 3] = 20
    expected = r.simple(bins, t)
    assert expected["recent"][0, 2, 2] == 1
    assert expected["weekly"][0, 2, 3] == 2
    before = r.features(bins, t)
    bins[r.VALID :] = 50
    np.testing.assert_array_equal(before, r.features(bins, t))
    for name, value in r.simple(bins, t).items():
        np.testing.assert_array_equal(value, expected[name])
    minutes = np.zeros((10, 10), dtype=int)
    minutes[4, 5] = 4
    forecasts = r.online(minutes, np.array([1]))
    minutes[5:] = 30
    for key, value in r.online(minutes, np.array([1])).items():
        assert value[0, 0, 5] > 0
        np.testing.assert_array_equal(value, forecasts[key])


def test_tie_credit_excludes_quiet_bins_only_from_hit_rate():
    y = np.array([[[0, 0, 0], [0, 1, 1], [1, 0, 0]]])
    mae, rmse, hit = r.metrics(y, np.zeros_like(y))
    assert mae == pytest.approx(1 / 3)
    assert rmse == pytest.approx((1 / 3) ** 0.5)
    assert hit == pytest.approx(0.5)


def test_call_counts_and_local_boundaries(tmp_path):
    path = tmp_path / "calls.csv"
    header = "event_id,timestamp,origin,passenger_count\n"
    row = "a,2026-01-05T00:05:00+05:30,5,4\n"
    path.write_text(header + row)
    minutes = r.read_minutes(path)
    assert minutes[5, 5] == minutes.sum() == 1
    for invalid in (
        row + row,
        row.replace("+05:30", ""),
        row.replace("01-05", "01-04"),
    ):
        path.write_text(header + invalid)
        with pytest.raises(ValueError):
            r.read_minutes(path)


def test_baselines_reject_access_to_future_observations():
    with pytest.raises(ValueError, match="chronological"):
        r.online(np.zeros((40, 10), dtype=int), np.array([8, 7]))
    with pytest.raises(ValueError, match="training"):
        r.simple(np.zeros((r.END, 10)), np.array([r.WEEK]))


def test_cpu_training_produces_three_finite_nonnegative_forecasts(monkeypatch):
    monkeypatch.setattr(r, "TRAIN", 288)
    monkeypatch.setattr(r, "VALID", 576)
    bins = np.random.default_rng(42).poisson(0.2, (576, 10))
    with r.threadpool_limits(limits=2):
        model = r.fit(bins)
        counts = model.predict(r.features(bins, np.array([576])))
    assert counts.shape == (30,)
    assert np.isfinite(counts).all() and (counts >= 0).all()


def test_invalid_poisson_candidate_does_not_discard_valid_model(monkeypatch):
    monkeypatch.setattr(r, "TRAIN", 24)
    monkeypatch.setattr(r, "VALID", 48)

    class Candidate:
        def __init__(self, max_leaf_nodes, **kwargs):
            self.max_leaf_nodes = max_leaf_nodes

        def fit(self, x, y):
            return self

        def predict(self, x):
            return np.full(len(x), 1.0 if self.max_leaf_nodes == 15 else np.inf)

    monkeypatch.setattr(r, "HistGradientBoostingRegressor", Candidate)
    assert r.fit(np.ones((48, 10))).max_leaf_nodes == 15


def test_live_lags_match_batch_at_every_split_without_reading_next_bin():
    bins = np.random.default_rng(42).poisson(0.5, (r.END, r.FLOORS))
    t = np.array([0, 1, 12, r.TRAIN, r.VALID, r.END - r.WEEK, r.END - 1])
    batch = r.features(bins, t)
    live = np.concatenate([r.features(bins[:i], np.array([i])) for i in t])
    np.testing.assert_array_equal(live, batch)

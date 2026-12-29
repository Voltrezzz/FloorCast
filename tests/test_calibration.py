import json

import pytest

from floorcast.archive_api import export
from floorcast.calibration import MODELS, Score, evaluate, metrics, radius
from floorcast.calibration_input import observed
from floorcast.profiles import preset
from scripts.calibrate import scenario_for, synthetic


def series():
    scenario = preset("office")
    zero = (0,) * len(scenario.building.floors)
    return scenario, [[zero] * 30 for _ in range(7)]


def test_forecast_precedes_target_and_selection_ignores_test():
    scenario, windows = series()
    baseline = evaluate(scenario, windows)
    # The only observed spike is inside the last 15-minute target.
    windows[-1][19] = (10, *windows[-1][19][1:])
    changed = evaluate(scenario, windows)
    for span, report in changed["horizons"].items():
        previous = baseline["horizons"][span]
        assert report["selected"] == previous["selected"]
        assert report["validation"] == previous["validation"]
        for name in MODELS:
            assert report["test"][name]["radius"] == previous["test"][name]["radius"]
    for name in MODELS:
        before = baseline["horizons"]["15"]["test"][name]
        after = changed["horizons"]["15"]["test"][name]
        assert after["bias"] == pytest.approx(before["bias"] - 5)
        assert after["radius"] is None
        assert after["coverage"] is None


def test_weekly_rolling_history_and_incomplete_targets():
    scenario, windows = series()
    for week, window in enumerate(windows):
        window[:] = [(week, *window[0][1:])] * 30
    # Only weeks 3–6 inform the final weekly projection.
    result = evaluate(scenario, windows)["horizons"]["15"]["test"]["weekly"]
    assert result["bias"] == -37.5
    windows[3][0] = None
    windows[-1][29] = None
    report = evaluate(scenario, windows)["horizons"]["15"]["test"]
    assert all(row["blocks"] == 1 for row in report.values())
    assert report["weekly"]["fallback_blocks"] == 1
    assert report["weekly"]["mae"] == report["floorcast"]["mae"]


def test_missing_windows_and_cold_start():
    scenario, windows = series()
    windows[4:] = [[None] * 30 for _ in range(3)]
    result = evaluate(scenario, windows)["horizons"]["1"]
    assert result["selected"] is None
    assert result["test"]["weekly"]["mae"] is None
    with pytest.raises(ValueError, match="No observed history"):
        evaluate(scenario, [[None] * 30 for _ in range(7)])


def test_interval_small_samples_and_truncation():
    errors = [Score(i, 0) for i in range(9)]
    assert radius(errors[:-1]) is None
    assert radius(errors) == 8
    assert radius(errors + [Score(9, 0)]) == 9
    assert radius([Score(i, 0) for i in range(19)]) == 17
    result = metrics([Score(0, 1), Score(2, 4)], 1)
    assert result["coverage"] == 0.5
    assert result["mean_width"] == 1.5
    assert metrics([Score(0, 0)], 0)["coverage"] == 1


def manifest(**changes):
    return json.dumps(
        {
            "scenario": preset("office").model_dump(),
            "coverage": [[[0, 30]] for _ in range(7)],
            "timezone": "Asia/Kolkata",
            "row_count": 1,
            **changes,
        }
    ).encode()


def dataset(*times):
    rows = [
        {
            "observation_id": i + 1,
            "source_event_id": f"secret-{i}",
            "observed_at": t,
            "origin": 0,
            "destination": 1,
            "direction": "up",
            "count": 5,
            "version": 1,
            "row_number": i + 2,
            "import_sha256": "abc",
        }
        for i, t in enumerate(times)
    ]
    return export(rows, "csv", "dataset").body


FINAL = "2026-02-16T02:30:30Z"


def test_observation_export_local_minutes_party_counts_and_privacy():
    coverage = [[[0, 30]] for _ in range(7)]
    coverage[-1] = [[0, 1], [2, 30]]
    csv = dataset(FINAL, "2026-02-16T02:31:00Z", "2026-02-16T03:00:00Z")
    report = observed(manifest(row_count=3, coverage=coverage), csv)
    assert report["outside_windows"] == report["censored"] == 1
    assert report["observed_minutes"][-1] == 29
    weekly = report["horizons"]["1"]["test"]["weekly"]
    assert weekly["blocks"] == 29
    assert weekly["mae"] == 1 / 29
    assert weekly["coverage"] == pytest.approx(28 / 29)
    assert "secret-" not in json.dumps(report)


def test_input_rejects_truncated_duplicate_unknown_or_naive_data():
    csv = dataset(FINAL)
    with pytest.raises(ValueError, match="Row count"):
        observed(manifest(row_count=2), csv)
    with pytest.raises(ValueError, match="Duplicate"):
        observed(
            manifest(row_count=2),
            dataset(FINAL, FINAL).replace(b"secret-1", b"secret-0"),
        )
    with pytest.raises(ValueError, match="Origin"):
        observed(manifest(), csv.replace(b",0,1,up", b",99,1,up"))
    with pytest.raises(ValueError, match="offset"):
        observed(manifest(), dataset(FINAL[:-1]))
    with pytest.raises(ValueError, match="No calls"):
        observed(manifest(timezone="UTC"), csv)


def test_input_rejects_dst_and_overlap():
    scenario = preset("office").model_dump()
    scenario["demand"]["starts_at"] = "2026-11-01T01:00"
    with pytest.raises(ValueError, match="ambiguous"):
        observed(
            manifest(scenario=scenario, timezone="America/New_York"), dataset(FINAL)
        )
    with pytest.raises(ValueError, match="overlapping"):
        observed(manifest(coverage=[[[0, 30], [29, 30]]] * 7), dataset(FINAL))


def test_controlled_shift_and_history_gap():
    scenario = scenario_for("office")
    reference = synthetic(scenario, "office", 123)
    shifted = synthetic(scenario, "early_end", 123)
    assert shifted[:-1] == reference[:-1]
    assert shifted[-1][:60] == reference[-1][:60]
    assert shifted[-1][60:120] != reference[-1][60:120]
    gap = synthetic(scenario, "gap", 123)
    reference[3][60:120] = [None] * 60
    assert gap == reference
    result = evaluate(scenario, gap)
    assert result == evaluate(scenario, gap)
    for span, report in result["horizons"].items():
        assert report["test"]["weekly"]["fallback_blocks"] == 60 // int(span)
        assert report["calibration"]["weekly"]["blocks"] == 240 // int(span)
        assert report["calibration"]["weekly"]["fallback_blocks"] == 60 // int(span)


def test_out_of_range_timestamp_has_a_safe_row_error():
    with pytest.raises(ValueError, match="row 2"):
        observed(manifest(), dataset("0001-01-01T00:00+01:00"))


def test_cli_input_limits_and_sanitized_errors(tmp_path, monkeypatch, capsys):
    from scripts.calibrate import main

    study = tmp_path / "study.json"
    calls = tmp_path / "calls.csv"
    monkeypatch.setattr("sys.argv", ["calibrate", "--observed", str(study), str(calls)])
    calls.write_bytes(dataset(FINAL))
    study.write_bytes(manifest(private_field="never-log-me"))
    with pytest.raises(SystemExit):
        main()
    assert "never-log-me" not in capsys.readouterr().err
    study.write_bytes(manifest())
    calls.write_bytes(b" " * (4 * 1024**2 + 1))
    with pytest.raises(SystemExit):
        main()
    assert "size limit" in capsys.readouterr().err


@pytest.mark.parametrize("span", [1, 5, 15])
def test_last_block_cannot_train_its_own_forecast(span):
    scenario = scenario_for("office")
    windows = synthetic(scenario, "office", 73101)
    before = evaluate(scenario, windows)["horizons"][str(span)]
    # Add calls at the start of the final block. No later block can adapt to them.
    row = windows[-1][-span]
    windows[-1][-span] = (row[0] + 100, *row[1:])
    after = evaluate(scenario, windows)["horizons"][str(span)]
    for key in ("validation", "selected", "calibration"):
        assert before[key] == after[key]
    for name in MODELS:
        a, b = before["test"][name], after["test"][name]
        assert a["radius"] == b["radius"]
        assert b["bias"] == pytest.approx(a["bias"] - 100 / a["blocks"])


@pytest.mark.parametrize(
    "base, stress",
    [("office", "calibration_gap"), ("early_end", "early_end_calibration_gap")],
)
def test_calibration_outage_preserves_test_targets_and_validation(base, stress):
    scenario = scenario_for("office")
    original = synthetic(scenario, base, 73101)
    reference = evaluate(scenario, original)
    masked = synthetic(scenario, stress, 73101)
    original[-2][60:120] = [None] * 60
    assert masked == original
    for span, report in evaluate(scenario, masked)["horizons"].items():
        prior = reference["horizons"][span]
        assert report["validation"] == prior["validation"]
        assert report["selected"] == prior["selected"]
        for name in MODELS:
            assert report["calibration"][name]["blocks"] == 180 // int(span)
            assert report["test"][name]["blocks"] == 240 // int(span)
            assert report["test"][name]["radius"] is not None
        assert report["test"]["weekly"]["fallback_blocks"] == 60 // int(span)

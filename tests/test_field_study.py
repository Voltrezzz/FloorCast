"""Generated fixtures only. No real building data in source control."""

import io
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from floorcast.api import create_app
from floorcast.calibration_input import observed

START = datetime(2026, 1, 5, 8, tzinfo=UTC)


def recording():
    lines = ["source_event_id,observed_at,origin,direction"]
    for week in range(7):
        for i in range(20):
            at = START + timedelta(weeks=week, minutes=i)
            lines.append(f"private-{week}-{i},{at.isoformat()},0,up")
    return "\n".join(lines).encode()


def log(start=0, end=240, weeks=range(7)):
    lines = ["started_at,ended_at"]
    for week in weeks:
        at = START + timedelta(weeks=week)
        lines.append(
            f"{(at + timedelta(seconds=start)).isoformat()},{(at + timedelta(minutes=end)).isoformat()}"
        )
    return ("\n".join(lines) + "\n").encode()


@pytest.fixture
def study():
    with TestClient(create_app()) as client:
        client.get("/api/view")
        params = {"source": "Study", "filename": "calls.csv", "timezone": "UTC"}

        def upload(token=None):
            return client.post(
                "/api/dataset-import",
                params=params,
                content=recording(),
                headers={"X-Import-Preview": token} if token else {},
            )

        info = upload(upload().json()["token"]).json()
        path = f"/api/datasets/{info['id']}/study.zip"
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "private, no-store"
        client.cookies.clear()
        client.get("/api/view")
        assert client.get(path).status_code == 404
    with ZipFile(io.BytesIO(response.content)) as archive:
        data = archive.read("calls.csv")
        template = json.loads(archive.read("study.json"))
    assert template["row_count"] == 140
    assert not any(template["coverage"])
    assert template["archive"]["version"] == 1
    template["timezone"] = "Asia/Kolkata"
    template["scenario"]["demand"].update(starts_at="2026-01-05T13:30", minutes=240)
    return template, data


def test_full_export_preflight_and_independent_coverage(study):
    template, data = study
    manifest = json.dumps(template).encode()
    check = observed(manifest, data, uptime=log(), check_only=True)
    assert check["complete_design"]
    assert "mae" not in json.dumps(check)
    assert "private-" not in json.dumps(check)
    assert check["horizons"]["15"]["calibration"]["complete"] == 16
    report = observed(manifest, data, uptime=log())
    assert report["horizons"]["15"]["test"]["weekly"]["mae"] == 0
    assert report["uptime_sha256"] == check["uptime_sha256"]
    assert report["archive"] == template["archive"]


def test_mismatched_csv_or_building(study):
    template, data = study
    with pytest.raises(ValueError, match="CSV mismatch"):
        observed(
            json.dumps(template).encode(),
            data.replace(b"private-1", b"other-id1"),
            uptime=log(),
        )
    template["scenario"]["building"]["name"] = "Another tower"
    with pytest.raises(ValueError, match="Configuration mismatch"):
        observed(json.dumps(template).encode(), data, uptime=log())


def test_partial_minutes_missing_weeks_and_small_calibration(study):
    template, data = study
    raw = json.dumps(template).encode()
    uptime = log(start=1, end=120, weeks=range(1, 7))
    check = observed(raw, data, uptime=uptime, check_only=True)
    assert check["observed_minutes"] == [0] + [119] * 6
    assert not check["complete_design"]
    span = check["horizons"]["15"]
    assert span["validation"] == {"complete": 7, "fallback": 7}
    assert span["test"] == {"complete": 7, "fallback": 0}
    assert not span["radius_available"]
    actual = observed(raw, data, uptime=uptime)
    assert actual["horizons"]["15"]["test"]["weekly"]["radius"] is None
    assert actual["censored"] == 26


def test_contradictory_or_invalid_recording_intervals(study):
    template, data = study
    manifest = json.dumps(template).encode()
    for bad in [
        log(start=200, end=1),
        log().replace(b"+00:00", b""),
        b"started_at,ended_at\n",
    ]:
        with pytest.raises(ValueError):
            observed(manifest, data, uptime=bad)
    template["coverage"][0] = [[0, 10]]
    with pytest.raises(ValueError, match="one coverage"):
        observed(json.dumps(template).encode(), data, uptime=log())


def test_coverage_alone_cannot_verify_input_alignment(study):
    template, data = study
    # Fully monitored, but unrelated dates for all calls.
    template["scenario"]["demand"]["starts_at"] = "2026-01-05T17:30"
    with pytest.raises(ValueError, match="No calls"):
        observed(
            json.dumps(template).encode(),
            data,
            uptime=log().replace(b"T12:00", b"T16:00").replace(b"T08:00", b"T12:00"),
            check_only=True,
        )


def test_contiguous_intervals_merge_before_discarding_partial_minutes(study):
    template, data = study
    intervals = (
        b"started_at,ended_at\n"
        b"2026-01-05T08:00:30Z,2026-01-05T08:01:00Z\n"
        b"2026-01-05T13:30:00+05:30,2026-01-05T13:30:30+05:30\n"
        b"2026-01-05T08:00:59Z,2026-01-05T08:01:59Z\n"
        b"2026-01-05T08:02:01Z,2026-01-05T08:03:00Z\n"
    )
    check = observed(
        json.dumps(template).encode(), data, uptime=intervals, check_only=True
    )
    assert check["observed_minutes"] == [1] + [0] * 6


def test_incomplete_archive_refuses_study_export(tmp_path):
    path = tmp_path / "generated.sqlite"
    with TestClient(create_app(database=path)) as client:
        client.get("/api/view")
        params = {"source": "Study", "filename": "calls.csv", "timezone": "UTC"}
        url = "/api/dataset-import"
        token = client.post(url, params=params, content=recording()).json()["token"]
        info = client.post(
            url, params=params, content=recording(), headers={"X-Import-Preview": token}
        ).json()
        with sqlite3.connect(path) as db:
            db.execute(
                "UPDATE imports SET added=added+1 WHERE dataset_id=?", (info["id"],)
            )
        assert client.get(f"/api/datasets/{info['id']}/study.zip").status_code == 409


@pytest.mark.parametrize("invalid", [b"08:00:00.0000001Z", b"09:00:00+00:60"])
def test_no_silent_rounding_or_offset_normalization(study, invalid):
    template, data = study
    with pytest.raises(ValueError):
        observed(
            json.dumps(template).encode(),
            data,
            uptime=log().replace(b"08:00:00+00:00", invalid),
        )


@pytest.mark.parametrize("key", ["version", "revision"])
def test_archive_metadata_bound_to_study(study, key):
    template, data = study
    template["archive"][key] += 1
    with pytest.raises(ValueError, match="Configuration mismatch"):
        observed(json.dumps(template).encode(), data, uptime=log())


def test_coverage_distinguishes_quiet_minutes_from_missing_minutes(study):
    template, data = study
    # Only the first 20 minutes contain calls. Minute 21 is silent.
    manifest = json.dumps(template).encode()
    quiet = observed(manifest, data, uptime=log(end=21), check_only=True)
    missing = observed(manifest, data, uptime=log(end=20), check_only=True)
    assert quiet["observed_minutes"] == [21] * 7
    assert missing["observed_minutes"] == [20] * 7
    assert quiet["horizons"]["1"]["test"]["complete"] == 21
    assert missing["horizons"]["1"]["test"]["complete"] == 20


@pytest.mark.parametrize("key", ["timezone", "minutes"])
def test_duplicate_study_fields_rejected(study, key):
    template, data = study
    field = f'"{key}":'
    manifest = json.dumps(template).replace(
        field, f'{field} "private-value", {field}', 1
    )
    with pytest.raises(ValueError, match="Duplicate JSON"):
        observed(manifest.encode(), data, uptime=log(), check_only=True)


def test_review_before_scoring(study, tmp_path, capsys, monkeypatch):
    from scripts.calibrate import main

    template, data = study
    manifest, calls, uptime, review = [
        tmp_path / name
        for name in ("study.json", "calls.csv", "uptime.csv", "check.json")
    ]
    manifest.write_text(json.dumps(template))
    calls.write_bytes(data)
    uptime.write_bytes(log())
    args = [
        "calibrate",
        "--observed",
        str(manifest),
        str(calls),
        "--uptime",
        str(uptime),
    ]
    monkeypatch.setattr("sys.argv", args + ["--check-only"])
    main()
    check = capsys.readouterr().out
    review.write_text(check)
    monkeypatch.setattr("sys.argv", args + ["--require-preflight", str(review)])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["preflight_verified"] is True
    assert "test" in report["horizons"]["15"]

    monkeypatch.setattr(
        "floorcast.calibration_input.evaluate", lambda *_: pytest.fail("scored")
    )
    for path, changed in [
        (manifest, manifest.read_bytes() + b" "),
        (uptime, log(end=239)),
        (
            review,
            json.dumps(dict(json.loads(check), revision="private-value")).encode(),
        ),
        (
            review,
            check.replace('"source":', '"source":"private-value","source":').encode(),
        ),
        (review, check.replace('"check_only": true', '"check_only": 1').encode()),
    ]:
        original = path.read_bytes()
        path.write_bytes(changed)
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 2
        output = capsys.readouterr()
        assert not output.out and "private-value" not in output.err
        path.write_bytes(original)

"""Use a dedicated temporary database for this test."""

import os
import secrets

import pytest
from fastapi.testclient import TestClient

from floorcast.api import create_app
from floorcast.profiles import preset

URL = os.getenv("FLOORCAST_TEST_POSTGRES")


@pytest.mark.skipif(not URL, reason="Requires a dedicated PostgreSQL test database")
def test_hosted_restore(monkeypatch):
    password = secrets.token_urlsafe()
    origin = "https://testserver"
    monkeypatch.setenv("FLOORCAST_ENV", "production")
    monkeypatch.setenv("FLOORCAST_ORIGIN", origin)
    monkeypatch.setenv("FLOORCAST_ADMIN_PASSWORD", password)

    def start():
        client = TestClient(
            create_app(database=URL), base_url=origin, headers={"Origin": origin}
        )
        client.auth = ("admin", password)

        def request_id(request):
            request.headers.setdefault("Idempotency-Key", secrets.token_urlsafe())

        client.event_hooks["request"].append(request_id)
        return client

    with start() as c:
        assert c.get("/api/view").status_code == 200
        session = c.cookies["floorcast"]
        c.post(
            "/api/control", json={"action": "request", "origin": 0, "destination": 2}
        ).raise_for_status()
        once = {"Idempotency-Key": secrets.token_urlsafe()}
        assert (
            c.post("/api/control", json={"action": "pause"}, headers=once).status_code
            == 200
        )
        assert (
            c.post("/api/control", json={"action": "pause"}, headers=once).status_code
            == 409
        )
        archive = c.get("/api/archive").json()
        run = str(archive["runs"][0]["id"])
        events = c.get("/api/archive/runs/" + run).json()
        assert events
        args = {
            "params": {"filename": "data.csv", "source": "test", "timezone": "UTC"},
            "content": b"id,timestamp,origin,direction\na,2026-01-01T00:00,1,down\n",
        }
        preview = c.post("/api/dataset-import", **args).json()
        dataset = c.post(
            "/api/dataset-import",
            **args,
            headers={"X-Import-Preview": preview["token"]},
        ).json()
        assert "id" in dataset, (dataset, preview)
        endpoint = "/api/datasets/" + str(dataset["id"])
        original = c.get(endpoint).json()
        args["content"] = b"id,timestamp,origin,direction\nb,2026-01-01T00:01,0,up\n"
        append = c.post("/api/dataset-import", **args).json()
        assert (
            c.post(
                "/api/dataset-import",
                **args,
                headers={"X-Import-Preview": append["token"]},
            ).json()["version"]
            == 2
        )
        result = c.post(
            "/api/experiments",
            json={
                "scenario": preset("hospital").model_dump(mode="json"),
                "seeds": [42],
            },
        )
        result.raise_for_status()
        report = result.json()
        url = "/api/experiments/" + str(report["id"])
    with start() as c:
        c.get("/api/view")
        assert c.get(url).status_code == 404
        c.cookies.clear()
        c.cookies.set("floorcast", session)
        assert c.get("/api/view").status_code == 200
        assert c.get("/api/archive").json() == archive
        assert c.get("/api/archive/runs/" + run).json() == events
        assert [r["source_event_id"] for r in c.get(endpoint).json()] == ["a", "b"]
        assert c.get(endpoint + "?version=1").json() == original
        assert len(c.get(endpoint + "/imports?version=1").json()) == 1
        assert c.get(endpoint + "/study.zip?version=1").status_code == 200
        study = c.get(endpoint + "/study.zip")
        assert study.status_code == 200 and study.content.startswith(b"PK")
        assert c.get(url).json()["runs"] == report["runs"]


@pytest.mark.skipif(not URL, reason="Requires a dedicated PostgreSQL test database")
def test_process_loss_after_acknowledged_checkpoint():
    import subprocess
    import sys

    from floorcast.storage import Archive

    # This child deliberately bypasses shutdown handlers and connection cleanup.
    child = """
import os,secrets
from floorcast.storage import Archive
from floorcast.viewer import Viewer
archive=Archive(os.environ["FLOORCAST_TEST_POSTGRES"])
key=secrets.token_urlsafe()
viewer=Viewer(0)
archive.save(key,viewer,new=True)
viewer.advance_to(4000)
archive.save(key,viewer)
print(key,flush=True)
os._exit(17)
"""
    result = subprocess.run(
        [sys.executable, "-c", child],
        check=False,
        timeout=25,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 17, result.stderr
    archive = Archive(URL)
    try:
        key = result.stdout.strip()
        run = archive.restore(key, 0)
        assert run.sim.now == 4000
        run.advance_to(10000)
        assert run.served == 1
        archive.db.connection.close()
        archive.save(key, run)
        assert archive.restore(key, 0).served == 1
    finally:
        archive.close()


@pytest.mark.skipif(not URL, reason="Requires a dedicated PostgreSQL test database")
def test_exclusive_writer_rollback_and_model_integrity():
    import psycopg

    from floorcast.storage import Archive
    from floorcast.viewer import Viewer

    archive = Archive(URL)
    try:
        with pytest.raises(psycopg.OperationalError, match="owns"):
            Archive(URL)
        key = secrets.token_urlsafe()
        run = Viewer(0)
        archive.save(key, run, new=True)
        with pytest.raises(RuntimeError, match="interrupt"), archive.db:
            archive.db.execute(
                "DELETE FROM demand_models WHERE run_id=?", (run.run_id,)
            )
            raise RuntimeError("interrupt")
        assert archive.restore(key, 0).run_id == run.run_id
        run.saved_cursor += 100
        with pytest.raises(RuntimeError, match="cursor"):
            archive.save(key, run)
        archive.db.execute("DELETE FROM demand_models WHERE run_id=?", (run.run_id,))
        with pytest.raises(RuntimeError, match="Missing model"):
            archive.restore(key, 0)
    finally:
        archive.close()


@pytest.mark.skipif(not URL, reason="Requires a dedicated PostgreSQL test database")
def test_clock_only_write_rejects_stale_time_and_recovers():
    from floorcast.storage import Archive
    from floorcast.viewer import Viewer

    archive = Archive(URL)
    try:
        key = secrets.token_urlsafe()
        first = Viewer(0)
        archive.save(key, first, new=True)
        stale = archive.restore(key, 0)
        first.advance_to(300)
        assert not first.uncommitted
        archive.save(key, first)
        stale.advance_to(100)
        with pytest.raises(RuntimeError, match="cursor"):
            archive.save(key, stale)
        archive.db.connection.close()
        assert archive.restore(key, 0).snapshot() == first.snapshot()
    finally:
        archive.close()


def test_archive_reopens_when_disconnecting_owner_releases_lock(monkeypatch):
    from unittest.mock import Mock

    from floorcast.postgres import Postgres

    connection = Mock()
    connection.execute.return_value.fetchone.side_effect = [
        {"held": False},
        {"held": True},
    ]
    monkeypatch.setattr(
        "floorcast.postgres.psycopg.connect", lambda *a, **kw: connection
    )
    archive = Postgres.__new__(Postgres)
    archive.url = "unused"
    assert archive.connect() is connection
    assert connection.execute.call_count == 2
    connection.close.assert_not_called()

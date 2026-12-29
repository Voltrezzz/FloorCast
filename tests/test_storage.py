import os
import secrets
import sqlite3

import pytest
from fastapi.testclient import TestClient

from floorcast.api import create_app


def test_restart_restores_paused_run_and_original_revision(tmp_path):
    path = tmp_path / "archive.sqlite"
    now = [0]
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        scenario = client.get("/api/view").json()["scenario"]
        scenario["building"]["name"] = "Archive tower"
        client.put("/api/config", json={"revision": 1, "scenario": scenario})
        client.post(
            "/api/control", json={"action": "request", "origin": 2, "destination": 0}
        )
        client.post("/api/control", json={"action": "play"})
        now[0] = 4500
        paused = client.post("/api/control", json={"action": "pause"}).json()
        saved = client.get("/api/archive").json()
        cookie = client.cookies.get("floorcast")

    with TestClient(create_app(lambda: now[0] + 100_000, database=path)) as client:
        client.cookies.set("floorcast", cookie)
        assert client.get("/api/view").json() == paused
        assert client.get("/api/archive").json() == saved
        assert [version["revision"] for version in saved["scenarios"]] == [2, 1]
        assert len(saved["runs"]) == 2
        assert (
            client.post("/api/control", json={"action": "reset"}).json()["revision"]
            == 2
        )
        assert len(client.get("/api/archive").json()["runs"]) == 3


def test_failed_checkpoint_rolls_back_commands_events_and_cursor(tmp_path):
    path = tmp_path / "archive.sqlite"
    now = [0]
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        initial = client.get("/api/view").json()
        with sqlite3.connect(path) as db:
            db.execute("""
                CREATE TRIGGER reject_next BEFORE INSERT ON run_events WHEN NEW.seq >= 3
                BEGIN SELECT RAISE(ABORT, 'test disk write failure'); END
            """)
        result = client.post(
            "/api/control", json={"action": "request", "origin": 2, "destination": 0}
        )
        assert result.status_code == 503
        with sqlite3.connect(path) as db:
            db.execute("DROP TRIGGER reject_next")
            assert db.execute("SELECT COUNT(*) FROM run_inputs").fetchone() == (0,)
            assert db.execute("SELECT COUNT(*) FROM run_events").fetchone() == (3,)
        assert client.get("/api/view").json() == initial
        assert (
            client.post(
                "/api/control",
                json={"action": "request", "origin": 2, "destination": 0},
            ).status_code
            == 200
        )


def test_running_checkpoint_resumes_paused_and_archive_omits_private_data(tmp_path):
    path = tmp_path / "archive.sqlite"
    now = [0]
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        client.get("/api/view")
        client.post("/api/control", json={"action": "play"})
        now[0] = 4100
        view = client.get("/api/view").json()
        run = client.get("/api/archive").json()["runs"][0]
        arrival = client.get(
            f"/api/archive/runs/{run['id']}?kind=arrival&source=manual"
        ).json()
        assert len(arrival) == 1
        assert arrival[0]["family"] == "demand" and arrival[0]["floor"] == 0
        assert arrival[0]["count"] == 0 and "destination" not in arrival[0]
        cookie = client.cookies.get("floorcast")
        client.cookies.clear()
        assert client.get(f"/api/archive/runs/{run['id']}").status_code == 403
        client.get("/api/view")
        assert client.get(f"/api/archive/runs/{run['id']}").status_code == 404

    now[0] = 100_000
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        client.cookies.set("floorcast", cookie)
        assert client.get("/api/view").json() == {**view, "running": False}
        assert client.get("/api/archive").json()["runs"][0]["state"] == "paused"
        client.post("/api/control", json={"action": "play"})
        now[0] += 6000
        resumed = client.get("/api/view").json()
        assert resumed["time_ms"] == 10_000 and resumed["served"] == 1
        assert not resumed["running"]


def test_recovery_rejects_inconsistent_event_prefix(tmp_path):
    path = tmp_path / "corrupt.sqlite"
    with TestClient(create_app(database=path)) as client:
        client.get("/api/view")
        cookie = client.cookies.get("floorcast")
    with sqlite3.connect(path) as db:
        db.execute("UPDATE run_events SET observed='{}' WHERE seq=2")
    with TestClient(create_app(database=path)) as client:
        client.cookies.set("floorcast", cookie)
        assert client.get("/api/view").status_code == 503


def test_fleet_checkpoint_replays_independent_motions_and_unserved_calls(tmp_path):
    path = tmp_path / "fleet.sqlite"
    now = [0]
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        scenario = client.get("/api/view").json()["scenario"]
        scenario["building"]["cars"] = [
            {},
            {
                "start": 2,
                "capacity": 3,
                "group": "service",
                "roles": ["staff"],
                "floor_ms": 3000,
            },
        ]
        client.put(
            "/api/config", json={"revision": 1, "scenario": scenario}
        ).raise_for_status()
        for role in ("passenger", "staff"):
            client.post(
                "/api/control",
                json={
                    "action": "request",
                    "origin": 0,
                    "destination": 1,
                    "role": role,
                    "group": "service",
                    "count": 3,
                    "load_kg": 230,
                    "urgent": True,
                },
            ).raise_for_status()
        client.post("/api/control", json={"action": "play"})
        now[0] = 4000
        saved = client.post("/api/control", json={"action": "pause"}).json()
        assert saved["unserved"] == 1 and saved["waiting"] == 3
        assert [c["motion"]["end_ms"] for c in saved["cars"]] == [7000, 6000]
        cookie = client.cookies.get("floorcast")
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        client.cookies.set("floorcast", cookie)
        assert client.get("/api/view").json() == saved
        client.post("/api/control", json={"action": "play"})
        now[0] = 50000
        final = client.get("/api/view").json()
        assert (
            final["served"] == 4
            and final["waiting"] == 0
            and final["empty_floors"] == 2
        )
        assert final["unserved"] == 1 and not final["can_play"]
        run_id = client.get("/api/archive").json()["runs"][0]["id"]
        rows = client.get(f"/api/archive/runs/{run_id}").json()
        assert [e["car_id"] for e in rows if e["kind"] == "assigned"] == ["E1", "E2"]
        assert "urgent" in next(
            e["reason"] for e in rows if e["kind"] == "assigned" and e["car_id"] == "E2"
        )
        assert all("destination" not in e for e in rows)
        assert client.get(f"/api/archive/runs/{run_id}?format=csv").status_code == 200


def test_same_cursor_cannot_rewind_saved_clock(tmp_path):
    import pytest

    from floorcast.storage import Archive
    from floorcast.viewer import Viewer

    archive = Archive(tmp_path / "clock.sqlite")
    try:
        first = Viewer(0)
        archive.save("owner", first, new=True)
        stale = archive.restore("owner", 0)
        first.advance_to(300)
        archive.save("owner", first)
        stale.advance_to(100)
        with pytest.raises(RuntimeError, match="cursor"):
            archive.save("owner", stale)
        assert archive.restore("owner", 0).sim.now == 300
    finally:
        archive.close()


def test_replaced_run_cannot_write_or_claim_next_revision(tmp_path):
    import pytest

    from floorcast.profiles import preset
    from floorcast.storage import Archive
    from floorcast.viewer import Viewer

    archive = Archive(tmp_path / "replace.sqlite")
    try:
        current = Viewer(0)
        archive.save("key", current, new=True)
        stale = archive.restore("key", 0)
        current.configure(0, preset("office"))
        archive.save("key", current, new=True)
        stale.advance_to(300)
        with pytest.raises(RuntimeError, match="cursor"):
            archive.save("key", stale)
        stale.configure(0, preset("hospital"))
        with pytest.raises(RuntimeError, match="cursor"):
            archive.save("key", stale, new=True)
        assert archive.restore("key", 0).snapshot() == current.snapshot()
    finally:
        archive.close()


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_restore_during_first_partial_minute_of_feed_outage(tmp_path, backend):
    from floorcast.config import Demand, Scenario
    from floorcast.maintenance import Coverage
    from floorcast.storage import Archive
    from floorcast.viewer import Viewer

    run = Viewer(0)
    run.configure(0, Scenario(demand=Demand(mode="hybrid", trips_per_person_hour=0)))
    run.maintain(Coverage(online=False))
    database = tmp_path / "gap.sqlite"
    if backend == "postgres":
        database = os.getenv("FLOORCAST_TEST_POSTGRES")
        if not database:
            pytest.skip("Requires a dedicated PostgreSQL test database")
    key = secrets.token_urlsafe()
    archive = Archive(database)
    try:
        archive.save(key, run, new=True)
        for at in (1500, 60000, 61500):
            run.advance_to(at)
            assert not run.uncommitted
            archive.save(key, run)
            run = archive.restore(key, 0)
            assert run.sim.now == at
        run.maintain(Coverage(online=True))
        run.advance_to(120000)
        assert run.forecast.censored_minutes == 2
        assert run.forecast.model.exposure == 0
    finally:
        archive.close()

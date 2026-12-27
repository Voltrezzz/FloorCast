import sqlite3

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

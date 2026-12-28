import sqlite3

from fastapi.testclient import TestClient

from floorcast.api import create_app


def control(client, kind, **kwargs):
    return client.post(
        "/api/control",
        json={"action": "maintenance", "maintenance": {"kind": kind, **kwargs}},
    )


def test_maintenance_commands_require_session_and_same_origin():
    with TestClient(create_app()) as client:
        payload = {
            "action": "maintenance",
            "maintenance": {"kind": "withdraw", "car_id": "E1", "reason": "Inspection"},
        }
        assert client.post("/api/control", json=payload).status_code == 403
        client.get("/api/view").raise_for_status()
        assert (
            client.post(
                "/api/control",
                json=payload,
                headers={"Origin": "https://elsewhere.example"},
            ).status_code
            == 403
        )
        assert (
            control(client, "withdraw", car_id="E2", reason="Invalid").status_code
            == 422
        )
        assert control(client, "withdraw", car_id="E1", reason=" ").status_code == 422
        assert (
            control(
                client, "diagnostic", car_id="E1", signal="sensor_link", reading=2
            ).status_code
            == 422
        )
        assert (
            client.get("/api/view").json()["cars"][0]["maintenance"]["status"]
            == "in_service"
        )


def test_restart_preserves_interleaving_coverage_and_scheduled_end(tmp_path):
    path = tmp_path / "run.sqlite"
    now = [0]
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        initial = client.get("/api/view").json()
        key = client.cookies.get("floorcast")
        scenario = initial["scenario"]
        scenario["building"]["cars"] = [{}, {}]
        scenario["demand"].update(mode="hybrid", minutes=5, trips_per_person_hour=0)
        client.put(
            "/api/config", json={"scenario": scenario, "revision": initial["revision"]}
        ).raise_for_status()
        control(
            client,
            "withdraw",
            car_id="E1",
            reason="Inspection",
            start_ms=65_000,
            end_ms=150_000,
        ).raise_for_status()
        client.post("/api/control", json={"action": "play"}).raise_for_status()
        now[0] = 62_000
        client.post(
            "/api/control", json={"action": "request", "origin": 0, "destination": 2}
        ).raise_for_status()
        control(client, "coverage", online=False).raise_for_status()
        client.post(
            "/api/control", json={"action": "request", "origin": 2, "destination": 0}
        ).raise_for_status()
        now[0] = 66_000
        before = client.post("/api/control", json={"action": "pause"}).json()
        assert before["cars"][0]["maintenance"]["status"] == "draining"
        assert not before["maintenance"]["feed_online"]
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        client.cookies.set("floorcast", key)
        assert client.get("/api/view").json() == before
        client.post("/api/control", json={"action": "play"}).raise_for_status()
        now[0] = 125_000
        control(client, "coverage", online=True).raise_for_status()
        now[0] = 180_000
        after = client.post("/api/control", json={"action": "pause"}).json()
        assert after["served"] == 2 and after["unserved"] == 0
        assert (
            after["maintenance"]["censored_minutes"] == 2
            and after["forecast"]["minutes"] == 1
        )
        assert all(car["car"]["available"] for car in after["cars"])
        run_id = client.get("/api/archive").json()["runs"][0]["id"]
        archive = f"/api/archive/runs/{run_id}?source=maintenance"
        rows = client.get(archive).json()
        assert all(
            r["family"] == "maintenance" and r["request_ref"] is None for r in rows
        )
        assert {r["kind"] for r in rows} == {
            "maintenance_scheduled",
            "maintenance_withdrawal",
            "maintenance_started",
            "maintenance_ended",
            "hall_feed_unavailable",
            "hall_feed_restored",
        }
        assert "maintenance_ended" in client.get(archive + "&format=csv").text
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        client.cookies.set("floorcast", key)
        assert client.get("/api/view").json() == after
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (4,)
        assert db.execute(
            "SELECT after_requests FROM run_controls ORDER BY seq"
        ).fetchall() == [(0,), (1,), (2,)]

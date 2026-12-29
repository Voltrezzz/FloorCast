"""Deterministic session lifecycle tests with an injectable wall clock."""

import os
import secrets

import pytest
from fastapi.testclient import TestClient

from floorcast.api import create_app


@pytest.mark.parametrize("hosted", [False, True])
def test_two_live_sessions_recover_last_clock_on_graceful_shutdown(
    tmp_path, monkeypatch, hosted
):
    database = os.getenv("FLOORCAST_TEST_POSTGRES") if hosted else tmp_path / "live.db"
    if not database:
        pytest.skip("Requires a dedicated PostgreSQL test database")
    password = secrets.token_urlsafe()
    origin = "https://testserver"
    monkeypatch.setenv("FLOORCAST_ADMIN_PASSWORD", password)
    monkeypatch.setenv("FLOORCAST_ORIGIN", origin)
    now = [0]

    def start():
        client = TestClient(
            create_app(lambda: now[0], database=database),
            base_url=origin,
            headers={"Origin": origin},
        )
        client.auth = ("admin", password)
        return client

    def control(client, **command):
        response = client.post(
            "/api/control",
            json=command,
            headers={"Idempotency-Key": secrets.token_urlsafe()},
        )
        response.raise_for_status()

    keys = []
    live = "wss://testserver/api/live"
    with start() as c:
        for speed in (1, 2):
            c.cookies.clear()
            c.get("/api/view").raise_for_status()
            keys.append(c.cookies["floorcast"])
            control(c, action="speed", speed=speed)
            control(c, action="play")
        assert keys[0] != keys[1]
        with c.websocket_connect(live, headers={"Origin": origin}) as second:
            assert second.receive_json()["speed"] == 2
            c.cookies.clear()
            c.cookies.set("floorcast", keys[0])
            c.get("/api/view").raise_for_status()
            with c.websocket_connect(live, headers={"Origin": origin}) as first:
                assert first.receive_json()["speed"] == 1
                now[0] = 375
                assert first.receive_json()["time_ms"] == 375
                assert second.receive_json()["time_ms"] == 750

    now[0] += 90000
    with start() as c:
        for speed, key in enumerate(keys, 1):
            c.cookies.clear()
            c.cookies.set("floorcast", key)
            view = c.get("/api/view").json()
            assert view["time_ms"] == 375 * speed
            assert not view["running"] and view["speed"] == speed
            with c.websocket_connect(live, headers={"Origin": origin}) as ws:
                assert ws.receive_json() == view
            assert c.get("/api/archive").json()["runs"][0]["state"] == "paused"


def test_silent_final_minute_is_durable_before_shutdown():
    now = [0]
    with TestClient(create_app(lambda: now[0])) as c:
        view = c.get("/api/view").json()
        scenario = view["scenario"]
        scenario["demand"].update(mode="automatic", minutes=1, trips_per_person_hour=0)
        c.put(
            "/api/config", json={"scenario": scenario, "revision": view["revision"]}
        ).raise_for_status()
        c.post("/api/control", json={"action": "play"}).raise_for_status()
        now[0] = 59500
        assert c.get("/api/view").json()["running"]
        now[0] = 60000
        final = c.get("/api/view").json()
        assert not final["running"]
        saved = c.get("/api/archive").json()["runs"][0]
        assert (saved["state"], saved["time_ms"]) == ("complete", 60000)
        forecast = c.get(f"/api/archive/runs/{saved['id']}/forecast").json()
        assert forecast == final["forecast"]


def test_archive_activity_renews_idle_window_then_expiry_pauses():
    from threading import Event

    now = [0]
    ticks = {1800001: Event(), 5400002: Event()}

    def clock():
        time = now[0]
        if time in ticks:
            ticks[time].set()
        return time

    with TestClient(create_app(clock)) as c:
        view = c.get("/api/view").json()
        scenario = view["scenario"]
        scenario["demand"].update(
            mode="automatic", minutes=120, trips_per_person_hour=0
        )
        c.put(
            "/api/config", json={"scenario": scenario, "revision": view["revision"]}
        ).raise_for_status()
        c.post("/api/control", json={"action": "play"}).raise_for_status()
        now[0] = 1799999
        c.get("/api/archive").raise_for_status()
        now[0] = 1800001
        assert ticks[now[0]].wait(3)
        assert c.get("/api/view").json()["running"]
        now[0] = 5400002
        assert ticks[now[0]].wait(3)
        assert not c.get("/api/view").json()["running"]


def test_failed_shutdown_write_does_not_drop_other_sessions(tmp_path, caplog):
    import sqlite3

    database = tmp_path / "sessions.db"
    now = [0]
    keys = []
    with TestClient(create_app(lambda: now[0], database=database)) as c:
        for _ in range(2):
            c.cookies.clear()
            c.get("/api/view").raise_for_status()
            keys.append(c.cookies["floorcast"])
            c.post("/api/control", json={"action": "play"}).raise_for_status()
        now[0] = 400
        for key in keys:
            c.cookies.clear()
            c.cookies.set("floorcast", key)
            assert c.get("/api/view").json()["time_ms"] == 400
        with sqlite3.connect(database) as db:
            db.execute("""CREATE TRIGGER fail_first BEFORE UPDATE ON runs
                WHEN OLD.id=1 AND NEW.time_ms>0
                BEGIN SELECT RAISE(ABORT, 'test write failure'); END""")
    assert "Could not checkpoint FloorCast run" in caplog.text
    with sqlite3.connect(database) as db:
        db.execute("DROP TRIGGER fail_first")
    with TestClient(create_app(database=database)) as c:
        for key, expected in zip(keys, [0, 400], strict=True):
            c.cookies.clear()
            c.cookies.set("floorcast", key)
            snapshot = c.get("/api/view").json()
            assert snapshot["time_ms"] == expected and not snapshot["running"]


def test_session_limit_keeps_existing_owners_available():
    with TestClient(create_app()) as c:
        for _ in range(100):
            c.cookies.clear()
            c.get("/api/view").raise_for_status()
        owner = c.cookies["floorcast"]
        c.cookies.clear()
        assert c.get("/api/view").status_code == 503
        c.cookies.set("floorcast", owner)
        c.get("/api/view").raise_for_status()
        assert len(c.get("/api/archive").json()["runs"]) == 1


def test_busy_experiment_rejects_overlap_but_allows_controls(monkeypatch):
    import asyncio
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from floorcast import benchmark_api
    from floorcast.benchmarks import Manifest
    from floorcast.profiles import preset

    entered, release = Event(), Event()
    real = benchmark_api.run_experiment

    async def gated(spec):
        entered.set()
        assert await asyncio.to_thread(release.wait, 10)
        return await real(spec)

    monkeypatch.setattr(benchmark_api, "run_experiment", gated)
    body = Manifest(
        version=5,
        scenario=preset("office"),
        seeds=(17,),
        policies=("collective", "look"),
    ).model_dump(mode="json")
    with TestClient(create_app()) as c, ThreadPoolExecutor(max_workers=1) as pool:
        c.get("/api/view").raise_for_status()
        first = pool.submit(c.post, "/api/experiments", json=body)
        try:
            assert entered.wait(5)
            assert c.post("/api/experiments", json=body).status_code == 429
            c.post("/api/control", json={"action": "play"}).raise_for_status()
            c.post("/api/control", json={"action": "pause"}).raise_for_status()
        finally:
            release.set()
        assert first.result(timeout=30).status_code == 201
        assert len(c.get("/api/experiments").json()) == 1


def test_config_change_archives_elapsed_playback_before_replacing_run():
    now = [0]
    with TestClient(create_app(lambda: now[0])) as client:
        view = client.get("/api/view").json()
        client.post(
            "/api/control", json={"action": "speed", "speed": 360}
        ).raise_for_status()
        client.post("/api/control", json={"action": "play"}).raise_for_status()
        now[0] = 35
        replacement = client.put(
            "/api/config",
            json={"scenario": view["scenario"], "revision": view["revision"]},
        )
        replacement.raise_for_status()
        assert replacement.json()["time_ms"] == 0
        prior = client.get("/api/archive").json()["runs"][1]
        assert (prior["state"], prior["time_ms"]) == ("complete", 10000)

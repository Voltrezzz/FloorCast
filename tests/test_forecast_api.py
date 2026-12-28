import sqlite3

import pytest
from fastapi.testclient import TestClient

from floorcast.api import create_app


def configure(client, scenario, revision=1):
    return client.put("/api/config", json={"scenario": scenario, "revision": revision})


def monitor(client):
    scenario = client.get("/api/view").json()["scenario"]
    scenario["demand"].update(
        mode="hybrid", minutes=15, seed=11, trips_per_person_hour=2
    )
    scenario["learning"].update(cold_start="prior", prior_strength=2)
    return scenario


def test_forecast_checkpoint_mid_minute_and_continuation(tmp_path):
    path = tmp_path / "run.sqlite"
    now = [0]
    with TestClient(create_app(lambda: now[0], database=path)) as c:
        initial = configure(c, monitor(c)).json()["forecast"]
        assert initial["status"] == "prior"
        c.post("/api/control", json={"action": "play"})
        now[0] = 310_100
        c.post(
            "/api/control", json={"action": "request", "origin": 2, "destination": 0}
        ).raise_for_status()
        paused = c.post("/api/control", json={"action": "pause"}).json()["forecast"]
        assert paused["observed_calls"] > 0 and paused["minutes"] == 5
        key = c.cookies.get("floorcast")
        run_id = c.get("/api/archive").json()["runs"][0]["id"]
        route = f"/api/archive/runs/{run_id}/forecast"
        assert c.get(route).json() == paused
    with TestClient(create_app(lambda: now[0], database=path)) as c:
        c.get("/api/view")
        assert c.get(route).status_code == 404
        c.cookies.clear()
        c.cookies.set("floorcast", key)
        assert c.get("/api/view").json()["forecast"] == paused
        c.post("/api/control", json={"action": "play"})
        now[0] += 60_000
        resumed = c.get("/api/view").json()["forecast"]
        assert resumed["minutes"] == 6
        reset = c.post("/api/control", json={"action": "reset"}).json()["forecast"]
        assert reset == initial and c.get(route).json() == resumed
        # Recreate the same inputs with smaller playback ticks.
        c.post("/api/control", json={"action": "play"})
        for step in (120_000, 120_000, 70_100):
            now[0] += step
            c.get("/api/view")
        c.post(
            "/api/control", json={"action": "request", "origin": 2, "destination": 0}
        )
        now[0] += 60_000
        assert c.get("/api/view").json()["forecast"] == resumed


def add_rows(client, data):
    url = "/api/dataset-import?filename=logs.csv&source=Measured"
    content = ("id,time,origin,direction,count\n" + data).encode()
    preview = client.post(url, content=content).json()
    return client.post(
        url, content=content, headers={"X-Import-Preview": preview["token"]}
    ).json()


def test_training_is_opt_in_cutoff_scoped_versioned_and_owner_bound(tmp_path):
    path = tmp_path / "history.sqlite"
    with TestClient(create_app(database=path)) as c:
        scenario = monitor(c)
        scenario["learning"]["cold_start"] = "pure"
        result = add_rows(
            c,
            "a,2026-01-05T02:29Z,1,up,90\nb,2026-01-05T02:30Z,2,down,5\nc,2026-01-05T02:31Z,2,down,7\n",
        )
        assert result["added"] == 3
        assert c.get("/api/view").json()["forecast"]["historical_calls"] == 0
        second = add_rows(c, "d,2026-01-05T02:28Z,0,up,3\n")
        assert second["version"] == 2
        scenario["learning"]["history"] = {
            "dataset_id": result["id"],
            "version": 1,
            "timezone": "Asia/Kolkata",
        }
        seeded = configure(c, scenario).json()["forecast"]
        assert seeded["historical_calls"] == 1 and seeded["observed_calls"] == 0
        assert seeded["calls_per_minute"] is None
        # The one earlier call is at 07:59, so it receives off-hour weight 0.1.
        assert seeded["floors"][1]["probability"] == pytest.approx(
            (0.5 + 0.1) / (1.5 + 0.1)
        )
        assert seeded["passengers_per_minute"] is None
        assert c.post(f"/api/datasets/{result['id']}/archive").status_code == 200
        key = c.cookies.get("floorcast")
        c.cookies.clear()
        c.get("/api/view")
        assert configure(c, scenario).status_code == 422
    with TestClient(create_app(database=path)) as c:
        c.cookies.set("floorcast", key)
        assert c.get("/api/view").json()["forecast"] == seeded
        scenario["learning"]["history"]["version"] = 2
        assert configure(c, scenario, 2).json()["forecast"]["historical_calls"] == 2
        scenario["learning"]["history"]["timezone"] = "Wrong/Region"
        assert configure(c, scenario, 3).status_code == 422
        scenario["learning"]["history"]["timezone"] = "UTC"
        scenario["building"]["name"] = "Different building"
        assert configure(c, scenario, 3).status_code == 422
        assert c.get("/api/view").json()["revision"] == 3


def test_model_checkpoint_corruption_is_rejected(tmp_path):
    path = tmp_path / "broken.sqlite"
    with TestClient(create_app(database=path)) as c:
        c.get("/api/view")
        key = c.cookies.get("floorcast")
    with sqlite3.connect(path) as db:
        db.execute("UPDATE demand_models SET parameters='{}'")
    with TestClient(create_app(database=path)) as c:
        c.cookies.set("floorcast", key)
        assert c.get("/api/view").status_code == 503

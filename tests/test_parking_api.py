from fastapi.testclient import TestClient

from floorcast.api import create_app


def test_restore_mid_observation_and_mid_move_then_export(tmp_path):
    path = tmp_path / "parking.sqlite"
    now = [0]
    with TestClient(create_app(lambda: now[0], database=path)) as client:
        config = client.get("/api/view").json()["scenario"]
        config["parking"]["policy"] = "lobby"
        client.put(
            "/api/config", json={"scenario": config, "revision": 1}
        ).raise_for_status()
        key = client.cookies.get("floorcast")
        client.post("/api/control", json={"action": "play"}).raise_for_status()
        now[0] = 95_000
        waiting = client.post("/api/control", json={"action": "pause"}).json()
        assert waiting["cars"][0]["parking"]["deadline_ms"] == 190_000
        assert waiting["can_play"] and waiting["served"] == 1

    with TestClient(create_app(lambda: now[0], database=path)) as client:
        client.cookies.set("floorcast", key)
        assert client.get("/api/view").json() == waiting
        client.post("/api/control", json={"action": "play"}).raise_for_status()
        now[0] = 191_000
        moving = client.post("/api/control", json={"action": "pause"}).json()
        assert moving["cars"][0]["parking"]["target"] == 0
        assert moving["motion"] == {"start_ms": 190_000, "end_ms": 192_000}
        assert moving["car"]["target"] == 1
        assert moving["forecast"] == waiting["forecast"]

    with TestClient(create_app(lambda: now[0], database=path)) as client:
        client.cookies.set("floorcast", key)
        assert client.get("/api/view").json() == moving
        client.post("/api/control", json={"action": "play"}).raise_for_status()
        now[0] += 10_000
        done = client.get("/api/view").json()
        assert done["car"]["floor"] == 0 and done["time_ms"] == 194_000
        assert done["empty_floors"] == done["parking_floors"] == 2
        assert done["parking_moves"] == done["served"] == 1 and not done["can_play"]
        assert done["forecast"] == waiting["forecast"]
        run = client.get("/api/archive").json()["runs"][0]
        route = f"/api/archive/runs/{run['id']}"
        rows = client.get(route + "?source=parking").json()
        assert all(
            r["family"] == "parking" and r["request_ref"] is None and r["count"] == 0
            for r in rows
        )
        assert [r["kind"] for r in rows].count("parking_landed") == 2
        assert "Return to L0" in client.get(route + "?format=csv").text
        reset = client.post("/api/control", json={"action": "reset"}).json()
        assert reset["parking_moves"] == 0 and reset["parking_floors"] == 0


def test_replay_zero_time_and_active_prediction_with_real_demand():
    from floorcast.storage import Archive
    from floorcast.viewer import Viewer
    from scripts.compare_parking import scenario

    archive = Archive(":memory:")
    run = Viewer(0)
    config = scenario("concentrated", 17)
    run.configure(
        0,
        config.model_copy(
            update={
                "parking": config.parking.model_copy(update={"policy": "immediate"})
            }
        ),
    )
    archive.save("owner", run, new=True)
    assert archive.restore("owner", 0).snapshot() == run.snapshot()
    # Recover after service, model updates and actual predictive moves.
    run.advance_to(1_300_000)
    assert run.parking_moves > 0
    archive.save("owner", run)
    replay = archive.restore("owner", 0)
    assert replay.snapshot() == run.snapshot()
    run.advance_to(3_000_000)
    replay.advance_to(3_000_000)
    assert run.snapshot() == replay.snapshot()
    assert run.uncommitted == replay.uncommitted
    archive.close()

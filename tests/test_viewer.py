import itertools

from fastapi.testclient import TestClient

from floorcast.api import create_app


def test_filtered_trip_and_reconnect():
    now = [0]
    with TestClient(create_app(lambda: now[0])) as client:
        initial = client.get("/api/view").json()
        assert initial["time_ms"] == 0 and not initial["running"]
        assert initial["car"]["target"] is None
        assert "request_id" not in str(initial) and "destination" not in str(initial)
        with client.websocket_connect("/api/live") as stream:
            assert stream.receive_json() == initial
            client.post("/api/control", json={"action": "play"})
            now[0] = 3000
            moving = stream.receive_json()
            while moving["time_ms"] < 3000:
                moving = stream.receive_json()
            assert moving["motion"] == {"start_ms": 3000, "end_ms": 7000}
            assert moving["car"]["target"] == 2
            assert moving["cursor"] > initial["cursor"]
            paused = client.post("/api/control", json={"action": "pause"}).json()
        now[0] = 12_000
        with client.websocket_connect("/api/live") as stream:
            assert stream.receive_json() == paused
            client.post("/api/control", json={"action": "play"})
            now[0] += 4000
            landed = client.get("/api/view").json()
            assert landed["time_ms"] == 7000
            assert landed["car"]["floor"] == 2 and landed["motion"] is None
            now[0] += 3000
            done = client.get("/api/view").json()
            assert done["served"] == 1 and done["waiting"] == 0
            assert not done["running"]


def test_controls_isolation_and_idle_boundary():
    now = [0]
    with TestClient(create_app(lambda: now[0])) as client:

        def control(action, **kwargs):
            return client.post("/api/control", json={"action": action, **kwargs})

        assert control("play").status_code == 403
        client.get("/api/view")
        original = client.cookies.get("floorcast")
        assert (
            client.post(
                "/api/control",
                headers={"origin": "https://other.invalid"},
                json={"action": "play"},
            ).status_code
            == 403
        )
        assert control("request", origin=1, destination=1).status_code == 422
        assert control("request", origin=True, destination=1).status_code == 422
        assert control("speed", speed=0).status_code == 422
        control("speed", speed=360)
        control("play")
        now[0] = 100
        result = client.get("/api/view").json()
        assert result["time_ms"] == 10000 and not result["running"]
        assert result["mean_ms"] == result["median_ms"] == result["p95_ms"] == 1000
        assert control("play").status_code == 409
        added = control("request", origin=1, destination=0).json()
        assert added["time_ms"] == 10000 and added["floors"][1]["waiting"] == 1
        control("play")
        now[0] += 100
        second = client.get("/api/view").json()
        assert second["empty_floors"] == 1 and second["served"] == 2
        assert second["floors"][0]["exited"] == 1
        assert second["mean_ms"] == 2000 and second["p95_ms"] == 3000
        client.cookies.clear()
        assert client.get("/api/view").json()["served"] == 0
        client.cookies.clear()
        client.cookies.set("floorcast", original)
        assert client.get("/api/view").json() == second
        reset = control("reset").json()
        assert reset["cursor"] > second["cursor"] and reset["time_ms"] == 0
        assert reset["speed"] == 1 and reset["waiting"] == 1


def test_simultaneous_requests_and_ordered_public_log():
    now = [0]
    with TestClient(create_app(lambda: now[0])) as client:
        client.get("/api/view")
        for _ in range(4):
            client.post(
                "/api/control",
                json={"action": "request", "origin": 2, "destination": 0},
            )
        client.post("/api/control", json={"action": "play"})
        now[0] += 50_000
        result = client.get("/api/view").json()
        assert result["served"] == 4 and result["waiting"] == 1
        log = result["events"]
        assert len(log) == 32
        assert all(
            b["seq"] == a["seq"] + 1 and b["time_ms"] >= a["time_ms"]
            for a, b in itertools.pairwise(log)
        )

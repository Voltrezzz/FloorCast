import secrets

import pytest
from fastapi.testclient import TestClient

from floorcast.api import create_app


def test_operator_gate_precedes_sessions_and_validation(monkeypatch):
    password = secrets.token_urlsafe()
    monkeypatch.setenv("FLOORCAST_ADMIN_PASSWORD", password)
    with TestClient(create_app(), base_url="https://testserver") as c:
        assert c.get("/api/view").status_code == 401
        auth = ("admin", password)
        assert c.get("/api/view", auth=auth).status_code == 200
        for method, path in [
            ("POST", "control"),
            ("PUT", "config"),
            ("POST", "config/validate"),
            ("POST", "experiments"),
            ("POST", "datasets/1/archive"),
            ("POST", "dataset-import"),
        ]:
            assert c.request(method, "/api/" + path).status_code == 401
        assert c.get("/api/view", auth=("admin", "incorrect")).status_code == 401
        assert (
            c.post(
                "/api/control",
                auth=auth,
                json={"action": "pause"},
                headers={"Origin": "https://outside.invalid"},
            ).status_code
            == 403
        )
        assert (
            c.post(
                "/api/control",
                auth=auth,
                json={"action": "pause"},
                headers={"Origin": "https://testserver"},
            ).status_code
            == 200
        )


def test_hosted_configuration_fails_closed(monkeypatch):
    monkeypatch.setenv("FLOORCAST_ENV", "production")
    monkeypatch.delenv("FLOORCAST_ADMIN_PASSWORD", raising=False)
    with pytest.raises(RuntimeError):
        create_app()


def test_roles_and_stream_ticket(monkeypatch):
    from starlette.websockets import WebSocketDisconnect

    password = secrets.token_urlsafe()
    for role in ("ADMIN", "VIEWER", "EDITOR", "OPERATOR"):
        monkeypatch.setenv(f"FLOORCAST_{role}_PASSWORD", password)
    headers = {"Origin": "https://testserver"}
    with TestClient(create_app(), base_url="https://testserver", headers=headers) as c:
        c.get("/api/view", auth=("viewer", password)).raise_for_status()
        for role in ("viewer", "editor", "operator"):
            auth = (role, password)
            c.post("/api/config/validate", auth=auth, json={}).raise_for_status()
            assert (
                c.post(
                    "/api/config/validate",
                    auth=auth,
                    json={},
                    headers={"Origin": "https://other.test"},
                ).status_code
                == 403
            )
            if role != "operator":
                assert (
                    c.put(
                        "/api/config", auth=auth, json={"revision": 1, "scenario": {}}
                    ).status_code
                    == 403
                )
            assert c.post(
                "/api/control", auth=auth, json={"action": "pause"}
            ).status_code == (200 if role == "operator" else 403)
            assert c.post("/api/datasets/999/archive", auth=auth).status_code == (
                404 if role == "editor" else 403
            )
        with c.websocket_connect("wss://testserver/api/live", headers=headers) as ws:
            assert ws.receive_json()["time_ms"] == 0
        c.cookies.delete("floorcast_stream")
        with (
            pytest.raises(WebSocketDisconnect),
            c.websocket_connect("wss://testserver/api/live", headers=headers),
        ):
            pass

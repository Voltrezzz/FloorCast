"""Role-based access for same-origin hosting behind HTTPS."""

import base64
import hmac
import os
import re
import secrets
import time
from urllib.parse import urlsplit

import psycopg
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import JSONResponse, Response

from .storage import owner_key, timestamp


def protect(app: FastAPI, database: object) -> None:
    password = os.getenv("FLOORCAST_ADMIN_PASSWORD")
    origin = os.getenv("FLOORCAST_ORIGIN")
    mode = os.getenv("FLOORCAST_ENV", "development")
    postgres = str(database).startswith(("postgresql://", "postgres://"))
    if mode not in {"development", "production"}:
        raise RuntimeError("Unknown FLOORCAST_ENV")
    if (mode == "production" or postgres) and (
        not postgres or not password or not origin
    ):
        raise RuntimeError(
            "Hosting requires PostgreSQL, operator password and HTTPS origin"
        )
    if origin:
        parsed = urlsplit(origin)
        if (
            not parsed.hostname
            or parsed.username
            or origin != "https://" + parsed.netloc
        ):
            raise RuntimeError(
                "Set FLOORCAST_ORIGIN to an HTTPS origin without a trailing slash"
            )
    accounts = {
        role: os.getenv(f"FLOORCAST_{role.upper()}_PASSWORD")
        for role in ("admin", "viewer", "editor", "operator")
    }
    if not origin and all(value is None for value in accounts.values()):
        return
    if not password or any(
        value is not None and len(value) < 20 for value in accounts.values()
    ):
        raise RuntimeError(
            "Use a generated operator password of at least 20 characters"
        )
    credentials = {
        role: b"Basic " + base64.b64encode(f"{role}:{value}".encode())
        for role, value in accounts.items()
        if value
    }
    app.state.stream_key = secrets.token_bytes(32)
    app.state.origin = origin

    @app.middleware("http")
    async def authenticate(request: Request, call_next):
        supplied = request.headers.get("authorization", "").encode()
        role = next(
            (
                name
                for name, token in credentials.items()
                if secrets.compare_digest(token, supplied)
            ),
            None,
        )
        if role is None:
            return Response(
                status_code=401, headers={"WWW-Authenticate": 'Basic realm="FloorCast"'}
            )
        if origin and (
            request.url.scheme != "https"
            or "https://" + request.headers.get("host", "") != origin
        ):
            return Response(status_code=403)
        if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get(
            "origin"
        ) != (origin or str(request.base_url).rstrip("/")):
            return Response(status_code=403)
        # All authenticated roles can validate their own draft for download.
        validation = (
            request.method == "POST" and request.url.path == "/api/config/validate"
        )
        mutation = request.method not in {"GET", "HEAD", "OPTIONS"} and not validation
        if mutation:
            path = request.url.path
            if role != "admin" and not (
                role == "operator"
                and path in {"/api/config", "/api/control", "/api/experiments"}
                or role == "editor"
                and (
                    path == "/api/dataset-import"
                    or re.fullmatch(r"/api/datasets/[0-9]+/archive", path)
                )
            ):
                return Response(status_code=403)
        if postgres and mutation:
            session = request.cookies.get("floorcast")
            if not session:
                return Response(status_code=403)
            key = request.headers.get("Idempotency-Key", "")
            if not re.fullmatch(r"[a-zA-Z0-9_-]{16,80}", key):
                return JSONResponse({"detail": "Supply an Idempotency-Key"}, 400)
            db = app.state.archive.db
            owner = owner_key(session)
            try:
                # Reserve before dispatch. A crash leaves an ambiguous request
                # blocked for manual review instead of repeating a possible write.
                saved = db.execute(
                    """INSERT INTO mutation_log(owner,request_key,actor,method,path,recorded_at)
                    SELECT ?,?,?,?,?,? WHERE EXISTS(SELECT 1 FROM runs WHERE owner=?)
                    ON CONFLICT(owner,request_key) DO NOTHING""",
                    (owner, key, role, request.method, path[:150], timestamp(), owner),
                )
                if not saved.rowcount:
                    return JSONResponse(
                        {
                            "detail": "Duplicate request or invalid session. Reload to check state."
                        },
                        409,
                    )
                response = await call_next(request)
                db.execute(
                    "UPDATE mutation_log SET status=? WHERE owner=? AND request_key=?",
                    (response.status_code, owner, key),
                )
            except psycopg.Error:
                return JSONResponse(
                    {"detail": "Check saved state before retrying"}, 503
                )
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "frame-ancestors 'none'; object-src 'none'; base-uri 'self'"
        )
        return response


def stream_ticket(app: FastAPI, key: str, expiry: int) -> str:
    signature = hmac.digest(
        app.state.stream_key, f"{key}:{expiry}".encode(), "sha256"
    ).hex()
    return f"{expiry}.{signature}"


def stream_allowed(socket: WebSocket, key: str | None) -> bool:
    app = socket.app
    if not hasattr(app.state, "stream_key"):
        return True
    expected = app.state.origin or "https://" + socket.headers["host"]
    if (
        not key
        or socket.headers.get("origin") != expected
        or socket.url.scheme != "wss"
    ):
        return False
    ticket = socket.cookies.get("floorcast_stream", "")
    if not re.fullmatch(r"[0-9]{10}\.[0-9a-f]{64}", ticket):
        return False
    expiry = int(ticket[:10])
    return time.time() < expiry and secrets.compare_digest(
        stream_ticket(app, key, expiry), ticket
    )

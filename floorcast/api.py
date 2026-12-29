"""Single-worker development server with resumable viewer sessions."""

import asyncio
import logging
import os
import secrets
import sqlite3
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from .archive_api import register_archive
from .benchmark_api import register_benchmarks
from .config import Category, Group, Role, Scenario
from .maintenance import MaintenanceCommand
from .operator_access import protect, stream_allowed, stream_ticket
from .profiles import preset
from .storage import Archive
from .viewer import Viewer

logger = logging.getLogger(__name__)


class Command(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    action: Literal["play", "pause", "reset", "speed", "request", "maintenance"]
    speed: int | None = None
    origin: int | None = None
    destination: int | None = None
    count: int = 1
    role: Role = "passenger"
    group: Group | None = None
    urgent: bool = False
    load_kg: int | None = None
    maintenance: MaintenanceCommand | None = None


class Configuration(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    revision: int
    scenario: Scenario


def monotonic_ms() -> int:
    return time.monotonic_ns() // 1_000_000


def same_origin(connection: Request | WebSocket) -> bool:
    origin = connection.headers.get("origin")
    host = connection.headers["host"]
    return origin in (None, f"http://{host}", f"https://{host}")


def create_app(
    clock: Callable[[], int] = monotonic_ms, *, database: Path | str = ":memory:"
) -> FastAPI:
    sessions: dict[str, Viewer] = {}
    archive: Archive

    def save(key: str, run: Viewer, *, new: bool = False):
        try:
            archive.save(key, run, new=new)
        except (sqlite3.Error, psycopg.Error, RuntimeError) as error:
            sessions.pop(key, None)
            logger.exception("Could not checkpoint FloorCast run")
            raise HTTPException(
                503, "Could not save run. Reload to recover the last checkpoint."
            ) from error

    def advance(key: str, run: Viewer, now: int) -> None:
        was_running = run.running
        run.advance(now)
        # A quiet demand horizon can finish between periodic clock writes.
        if (
            run.uncommitted
            or run.sim.now - run.saved_ms >= 1000
            or (was_running and not run.running)
        ):
            save(key, run)

    def restore(key: str | None) -> Viewer | None:
        if not key:
            return None
        if key not in sessions:
            if len(sessions) >= 100:
                raise HTTPException(503, "Too many active sessions")
            try:
                run = archive.restore(key, clock())
            except (RuntimeError, ValueError, sqlite3.Error, psycopg.Error) as error:
                logger.exception("Could not restore FloorCast run")
                raise HTTPException(503, "Saved run could not be recovered") from error
            if run is not None:
                sessions[key] = run
        return sessions.get(key)

    async def tick():
        while True:
            now = clock()
            for key, run in list(sessions.items()):
                if now - run.last_seen > 1_800_000:
                    try:
                        advance(key, run, now)
                        run.running = False
                        save(key, run)
                    except HTTPException:
                        pass
                    sessions.pop(key, None)
                else:
                    try:
                        advance(key, run, now)
                    except HTTPException:
                        continue
            await asyncio.sleep(0.05)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        nonlocal archive
        archive = Archive(database)
        app.state.archive = archive
        try:
            async with asyncio.TaskGroup() as group:
                task = group.create_task(tick())
                try:
                    yield
                finally:
                    task.cancel()
            # The tick task has stopped. Persist the last simulated instant
            # without advancing through shutdown or the next startup.
            for key, run in list(sessions.items()):
                if run.running:
                    run.running = False
                    try:
                        save(key, run)
                    except HTTPException:
                        # save logged the failure. Finish the other sessions.
                        continue
        finally:
            sessions.clear()
            archive.close()

    app = FastAPI(lifespan=lifespan)
    protect(app, database)

    @app.exception_handler(psycopg.Error)
    @app.exception_handler(sqlite3.Error)
    async def unavailable(request: Request, error: Exception):
        return Response(
            '{"detail":"Archive temporarily unavailable"}',
            status_code=503,
            media_type="application/json",
        )

    @app.get("/api/view")
    async def view(request: Request, response: Response):
        key = request.cookies.get("floorcast")
        now = clock()
        run = restore(key)
        if run is None:
            if len(sessions) >= 100:
                raise HTTPException(503, "Too many active sessions")
            key = secrets.token_urlsafe()
            run = Viewer(now)
            save(key, run, new=True)
            sessions[key] = run
            response.set_cookie(
                "floorcast",
                key,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
                max_age=90 * 24 * 60 * 60,
            )
        if hasattr(app.state, "stream_key"):
            response.set_cookie(
                "floorcast_stream",
                stream_ticket(app, key, int(time.time()) + 300),
                max_age=300,
                httponly=True,
                secure=True,
                samesite="strict",
                path="/api/live",
            )
        response.headers["Cache-Control"] = "no-store"
        run.last_seen = now
        advance(key, run, now)
        return run.snapshot()

    def session_for(request: Request) -> Viewer:
        run = (
            restore(request.cookies.get("floorcast")) if same_origin(request) else None
        )
        if not run:
            raise HTTPException(403, "Invalid session or origin")
        run.last_seen = clock()
        return run

    @app.get("/api/presets/{category}")
    async def building_preset(category: Category) -> Scenario:
        return preset(category)

    @app.post("/api/config/validate")
    async def validate_draft(scenario: Scenario) -> Scenario:
        """Validate all draft fields without reading history or starting a run."""
        return scenario

    @app.put("/api/config")
    async def configure(request: Request, config: Configuration):
        run = session_for(request)
        if config.revision != run.revision:
            raise HTTPException(
                409, "Configuration changed in another tab. Reopen the editor."
            )
        now = clock()
        key = request.cookies["floorcast"]
        # Capture elapsed playback since the last tick before replacing the run.
        run.advance(now)
        save(key, run)
        try:
            run.configure(
                now, config.scenario, archive.training_rows(key, config.scenario)
            )
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        run.last_seen = now
        save(key, run, new=True)
        return run.snapshot()

    @app.post("/api/control")
    async def control(request: Request, command: Command):
        run = session_for(request)
        now = clock()
        run.last_seen = now
        key = request.cookies["floorcast"]
        advance(key, run, now)
        match command.action:
            case "reset":
                save(key, run)
                run.reset(now)
            case "play":
                if not run.can_play:
                    raise HTTPException(409, "Add a request or reset the run")
                run.running = True
            case "pause":
                run.running = False
            case "speed":
                if command.speed not in (1, 2, 5, 10, 60, 360):
                    raise HTTPException(422, "Unsupported speed")
                run.speed = command.speed
            case "maintenance":
                if command.maintenance is None:
                    raise HTTPException(422, "Provide a maintenance action")
                try:
                    run.maintain(command.maintenance)
                except ValueError as error:
                    raise HTTPException(422, str(error)) from error
            case "request":
                if command.origin is None or command.destination is None:
                    raise HTTPException(422, "Choose both floors")
                try:
                    run.add(
                        command.origin,
                        command.destination,
                        command.count,
                        role=command.role,
                        group=command.group,
                        urgent=command.urgent,
                        load_kg=command.load_kg,
                    )
                except ValueError as error:
                    raise HTTPException(422, str(error)) from error
        run.cursor += 1
        save(key, run, new=command.action == "reset")
        return run.snapshot()

    @app.websocket("/api/live")
    async def live(socket: WebSocket):
        key = socket.cookies.get("floorcast")
        if not stream_allowed(socket, key):
            await socket.close(code=1008)
            return
        try:
            run = restore(key) if same_origin(socket) else None
        except HTTPException:
            await socket.close(code=1013)
            return
        if not run:
            await socket.close(code=1008)
            return
        await socket.accept()
        cursor = -1
        try:
            while sessions.get(key) is run:
                run.last_seen = clock()
                advance(key, run, run.last_seen)
                if cursor != run.cursor:
                    cursor = run.cursor
                    await socket.send_json(run.snapshot())
                try:
                    message = await asyncio.wait_for(socket.receive(), timeout=0.05)
                    if message["type"] == "websocket.disconnect":
                        break
                except TimeoutError:
                    continue
        except WebSocketDisconnect:
            return
        except HTTPException:
            await socket.close(code=1013)
        else:
            await socket.close(code=1013)

    register_archive(app, lambda: archive, session_for)
    register_benchmarks(app, lambda: archive, session_for)

    dist = Path(__file__).resolve().parents[1] / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app(
    database=os.getenv("DATABASE_URL")
    or os.environ.get("FLOORCAST_DATABASE", ".floorcast/archive.sqlite3")
)

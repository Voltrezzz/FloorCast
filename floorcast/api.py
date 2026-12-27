"""Single-worker development server for isolated, in-memory viewer sessions."""

import asyncio
import secrets
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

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

from .viewer import Viewer


class Command(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    action: Literal["play", "pause", "reset", "speed", "request"]
    speed: int | None = None
    origin: int | None = None
    destination: int | None = None


def monotonic_ms() -> int:
    return time.monotonic_ns() // 1_000_000


def same_origin(connection: Request | WebSocket) -> bool:
    origin = connection.headers.get("origin")
    host = connection.headers["host"]
    return origin in (None, f"http://{host}", f"https://{host}")


def create_app(clock: Callable[[], int] = monotonic_ms) -> FastAPI:
    sessions: dict[str, Viewer] = {}

    async def tick():
        while True:
            now = clock()
            for key, run in list(sessions.items()):
                if now - run.last_seen > 1_800_000:
                    del sessions[key]
                else:
                    run.advance(now)
            await asyncio.sleep(0.05)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with asyncio.TaskGroup() as group:
            task = group.create_task(tick())
            try:
                yield
            finally:
                task.cancel()

    app = FastAPI(lifespan=lifespan)

    @app.get("/api/view")
    async def view(request: Request, response: Response):
        key = request.cookies.get("floorcast")
        now = clock()
        if key not in sessions:
            if len(sessions) >= 100:
                raise HTTPException(503, "Too many active sessions")
            key = secrets.token_urlsafe()
            sessions[key] = Viewer(now)
            response.set_cookie(
                "floorcast",
                key,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
            )
        response.headers["Cache-Control"] = "no-store"
        run = sessions[key]
        run.last_seen = now
        run.advance(now)
        return run.snapshot()

    @app.post("/api/control")
    async def control(request: Request, command: Command):
        run = sessions.get(request.cookies.get("floorcast"))
        if not run or not same_origin(request):
            raise HTTPException(403, "Invalid session or origin")
        now = clock()
        run.last_seen = now
        run.advance(now)
        match command.action:
            case "reset":
                run.reset(now)
            case "play":
                if not run.sim.pending:
                    raise HTTPException(409, "Add a request or reset the run")
                run.running = True
            case "pause":
                run.running = False
            case "speed":
                if command.speed not in (1, 2, 5, 10, 60, 360):
                    raise HTTPException(422, "Unsupported speed")
                run.speed = command.speed
            case "request":
                if command.origin is None or command.destination is None:
                    raise HTTPException(422, "Choose both floors")
                try:
                    run.add(command.origin, command.destination)
                except ValueError as error:
                    raise HTTPException(422, str(error)) from error
        run.cursor += 1
        return run.snapshot()

    @app.websocket("/api/live")
    async def live(socket: WebSocket):
        run = sessions.get(socket.cookies.get("floorcast"))
        if not run or not same_origin(socket):
            await socket.close(code=1008)
            return
        await socket.accept()
        cursor = -1
        try:
            while True:
                run.last_seen = clock()
                run.advance(run.last_seen)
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

    dist = Path(__file__).resolve().parents[1] / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app()

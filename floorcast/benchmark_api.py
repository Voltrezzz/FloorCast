"""Session-owned, bounded experiments on the development server."""

import asyncio
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response

from .archive_api import export
from .benchmarks import Manifest
from .storage import Archive, owner_key, timestamp
from .viewer import Viewer


async def run_experiment(spec: Manifest) -> dict:
    """Use a fresh interpreter without forwarding service credentials."""
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "floorcast.benchmarks",
        "--stdin",
        cwd=Path(__file__).resolve().parents[1],
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={"PATH": os.defpath, "PYTHONUTF8": "1"},
    )
    try:
        stdout, _ = await asyncio.wait_for(
            process.communicate(spec.model_dump_json().encode()), timeout=60
        )
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()
    if process.returncode:
        raise ValueError(
            "Experiment could not complete. Check scenario size and parameters."
        )
    return json.loads(stdout)


def register_benchmarks(
    app: FastAPI,
    storage: Callable[[], Archive],
    session_for: Callable[[Request], Viewer],
):
    running = asyncio.Lock()

    def owner(request: Request):
        session_for(request)
        return owner_key(request.cookies["floorcast"])

    @app.get("/api/experiments")
    async def history(request: Request):
        rows = storage().db.execute(
            "SELECT id, building, recorded_at FROM experiments WHERE owner=? ORDER BY id DESC",
            (owner(request),),
        )
        return [dict(row) for row in rows]

    @app.post("/api/experiments", status_code=201)
    async def create(request: Request, spec: Manifest):
        key = owner(request)
        arms = len(spec.policies) + int(spec.withdrawal is not None)
        if arms * len(spec.seeds) > 30 or spec.scenario.demand.minutes > 120:
            raise HTTPException(422, "Use the CLI above 30 runs or 120 minutes")
        if running.locked():
            raise HTTPException(429, "Another experiment is running")
        async with running:
            try:
                result = await run_experiment(spec)
            except TimeoutError as exc:
                raise HTTPException(
                    504, "Experiment exceeded 60 seconds. Use the CLI for a longer run."
                ) from exc
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            db = storage().db
            with db:
                row = db.execute(
                    "INSERT INTO experiments(owner,recorded_at,building,report) VALUES(?,?,?,?) RETURNING id",
                    (
                        key,
                        timestamp(),
                        spec.scenario.building.name,
                        json.dumps(result, allow_nan=False),
                    ),
                ).fetchone()
            return {"id": row["id"], **result}

    @app.get("/api/experiments/{study_id}")
    async def read(
        request: Request, study_id: int, format: Literal["json", "csv"] = "json"
    ):
        row = (
            storage()
            .db.execute(
                "SELECT report FROM experiments WHERE owner=? AND id=?",
                (owner(request), study_id),
            )
            .fetchone()
        )
        if not row:
            raise HTTPException(404, "Experiment not found")
        if format == "json":
            return Response(
                row["report"],
                media_type="application/json",
                headers={"Cache-Control": "no-store"},
            )
        data = json.loads(row["report"])
        return export(
            [
                {
                    "seed": r["seed"],
                    "policy": r["policy"],
                    "withdrawal": bool(data["manifest"]["withdrawal"])
                    and group == "runs",
                    **r.get("effective", {}),
                    **r["metrics"],
                }
                for group in ("runs", "healthy")
                for r in data[group]
            ],
            "csv",
            "experiment",
        )

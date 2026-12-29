"""Session-scoped routes for simulation history and observational datasets."""

import asyncio
import csv
import io
import re
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
from openpyxl import Workbook

from .config import Scenario
from .datasets import MAX_BYTES, MAX_DATASET_ROWS, commit, preview
from .field_study import study_zip
from .storage import Archive, owner_key, timestamp
from .viewer import Viewer


def export(
    rows: list[dict], kind: Literal["csv", "json", "xlsx"], name: str
) -> Response | list[dict]:
    if kind == "json":
        return rows
    disposition = {"Content-Disposition": f'attachment; filename="{name}.{kind}"'}
    if kind == "xlsx":
        book = Workbook(write_only=True)
        sheet = book.create_sheet("Observations")
        if rows:
            sheet.append(list(rows[0]))
            for row in rows:
                sheet.append(list(row.values()))
        binary = io.BytesIO()
        book.save(binary)
        return Response(
            binary.getvalue(),
            headers=disposition,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers=disposition,
    )


def register_archive(
    app: FastAPI,
    storage: Callable[[], Archive],
    session_for: Callable[[Request], Viewer],
):
    def key_for(request: Request) -> str:
        session_for(request)
        return request.cookies["floorcast"]

    def dataset_for(request: Request, dataset_id: int, version: int | None = None):
        owner = owner_key(key_for(request))
        row = (
            storage()
            .db.execute(
                "SELECT * FROM datasets WHERE id=? AND owner=?", (dataset_id, owner)
            )
            .fetchone()
        )
        if row is None or (version is not None and version > row["version"]):
            raise HTTPException(404, "Dataset or version not found")
        return row

    @app.get("/api/archive")
    async def history(request: Request):
        return storage().history(key_for(request))

    @app.get("/api/archive/scenarios/{revision}")
    async def scenario(request: Request, revision: int):
        row = (
            storage()
            .db.execute(
                "SELECT scenario FROM scenario_versions WHERE owner=? AND revision=?",
                (owner_key(key_for(request)), revision),
            )
            .fetchone()
        )
        if row is None:
            raise HTTPException(404, "Scenario revision not found")
        return Response(row["scenario"], media_type="application/json")

    @app.get("/api/archive/runs/{run_id}/forecast")
    async def forecast(request: Request, run_id: int):
        row = (
            storage()
            .db.execute(
                """
            SELECT forecast FROM demand_models JOIN runs ON runs.id=demand_models.run_id
            WHERE runs.owner=? AND runs.id=?
        """,
                (owner_key(key_for(request)), run_id),
            )
            .fetchone()
        )
        if row is None:
            raise HTTPException(404, "No forecast checkpoint for this run")
        return Response(row["forecast"], media_type="application/json")

    @app.get("/api/archive/runs/{run_id}")
    async def events(
        request: Request,
        run_id: int,
        after: int = -1,
        floor: int | None = None,
        kind: str | None = None,
        source: str | None = None,
        limit: Annotated[int, Query(ge=1, le=20000)] = 100,
        format: Literal["csv", "json"] = "json",
    ):
        rows = storage().run_events(
            key_for(request),
            run_id,
            after=after,
            floor=floor,
            kind=kind,
            source=source,
            limit=limit,
        )
        if rows is None:
            raise HTTPException(404, "Run not found")
        return export(rows, format, f"run-{run_id}")

    @app.get("/api/datasets")
    async def datasets(request: Request):
        owner = owner_key(key_for(request))
        return [
            dict(row)
            for row in storage().db.execute(
                """SELECT id, source, revision, version, created_at, archived_at,
            (SELECT COUNT(*) FROM observations WHERE dataset_id=datasets.id) AS row_count
            FROM datasets WHERE owner=? ORDER BY id DESC""",
                (owner,),
            )
        ]

    def observation_rows(
        dataset_id: int,
        version: int,
        after: int,
        floor: int | None,
        direction: str | None,
        limit: int,
    ) -> list[dict]:
        return [
            dict(row)
            for row in storage().db.execute(
                """SELECT observations.id AS observation_id, source_event_id, observed_at, origin, destination, direction, count,
            observations.version, row_number, imports.sha256 AS import_sha256
            FROM observations JOIN imports USING(dataset_id, version)
            WHERE dataset_id=? AND observations.version<=? AND observations.id>? AND (CAST(? AS TEXT) IS NULL OR origin=?)
            AND (CAST(? AS TEXT) IS NULL OR direction=?) ORDER BY observations.id LIMIT ?""",
                (dataset_id, version, after, floor, floor, direction, direction, limit),
            )
        ]

    @app.get("/api/datasets/{dataset_id}/study.zip")
    async def study_download(
        request: Request,
        dataset_id: int,
        version: Annotated[int | None, Query(ge=1)] = None,
    ):
        dataset = dataset_for(request, dataset_id, version)
        revision = dataset["revision"]
        version = version if version is not None else dataset["version"]
        stored = (
            storage()
            .db.execute(
                "SELECT scenario FROM scenario_versions WHERE owner=? AND revision=?",
                (dataset["owner"], revision),
            )
            .fetchone()
        )
        rows = observation_rows(dataset_id, version, 0, None, None, MAX_DATASET_ROWS)
        history = (
            storage()
            .db.execute(
                "SELECT COUNT(*) AS versions, SUM(added) AS total FROM imports WHERE dataset_id=? AND version<=?",
                (dataset_id, version),
            )
            .fetchone()
        )
        if history["versions"] != version or history["total"] != len(rows):
            raise HTTPException(409, "Observation count conflicts with import history")

        scenario = Scenario.model_validate_json(stored["scenario"])

        def package() -> bytes:
            return study_zip(
                scenario,
                revision,
                version,
                len(rows),
                export(rows, "csv", "calls").body,
            )

        body = await asyncio.to_thread(package)
        return Response(
            body,
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="floorcast-study-{dataset_id}-v{version}.zip"',
                "Cache-Control": "private, no-store",
            },
        )

    @app.get("/api/datasets/{dataset_id}")
    async def dataset(
        request: Request,
        dataset_id: int,
        version: Annotated[int | None, Query(ge=1)] = None,
        floor: int | None = None,
        direction: Literal["up", "down"] | None = None,
        after: int = 0,
        limit: Annotated[int, Query(ge=1, le=MAX_DATASET_ROWS)] = 100,
        format: Literal["csv", "json", "xlsx"] = "json",
    ):
        dataset = dataset_for(request, dataset_id, version)
        version = version if version is not None else dataset["version"]
        rows = observation_rows(
            dataset_id,
            version,
            after,
            floor,
            direction,
            limit,
        )
        return export(rows, format, f"dataset-{dataset_id}-v{version}")

    @app.get("/api/datasets/{dataset_id}/imports")
    async def imports(
        request: Request,
        dataset_id: int,
        version: Annotated[int | None, Query(ge=1)] = None,
    ):
        dataset = dataset_for(request, dataset_id, version)
        return [
            dict(row)
            for row in storage().db.execute(
                "SELECT * FROM imports WHERE dataset_id=? AND version<=? ORDER BY version DESC",
                (dataset_id, version if version is not None else dataset["version"]),
            )
        ]

    @app.post("/api/datasets/{dataset_id}/archive")
    async def archive_dataset(request: Request, dataset_id: int):
        dataset_for(request, dataset_id)
        db = storage().db
        with db:
            db.execute(
                "UPDATE datasets SET archived_at=? WHERE id=? AND archived_at IS NULL",
                (timestamp(), dataset_id),
            )
        return {"id": dataset_id, "archived": True}

    @app.post("/api/dataset-import")
    async def ingest(
        request: Request,
        source: Annotated[str, Query(max_length=64)],
        filename: Annotated[str, Query(max_length=128)],
        timezone: Annotated[str | None, Query(max_length=64)] = None,
        confirmation: Annotated[
            str | None, Header(alias="X-Import-Preview", max_length=64)
        ] = None,
    ):
        session_for(request)
        source = source.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._()-]{0,63}", source):
            raise HTTPException(
                422, "Use a source name starting with a letter or digit"
            )
        if filename != Path(filename).name or any(ord(char) < 32 for char in filename):
            raise HTTPException(422, "Use a filename without a directory")
        buffer = bytearray()
        async for chunk in request.stream():
            if len(buffer) + len(chunk) > MAX_BYTES:
                raise HTTPException(413, "Use a file no larger than 1 MiB")
            buffer.extend(chunk)
        run = session_for(request)
        owner = owner_key(request.cookies["floorcast"])
        db = storage().db
        try:
            result = preview(
                db,
                owner,
                run.revision,
                run.scenario.building.floor_numbers,
                source,
                filename,
                timezone,
                bytes(buffer),
            )
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        if confirmation is None:
            result["rows"] = result["rows"][:20]
            result["error_count"] = len(result["errors"])
            result["errors"] = result["errors"][:20]
            return result
        if confirmation != result["token"]:
            raise HTTPException(409, "The file or dataset changed. Run preview again.")
        if result["errors"]:
            raise HTTPException(422, "Correct invalid rows before importing")
        return commit(
            db, owner, run.revision, source, filename, timezone, result, timestamp()
        )

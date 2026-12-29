"""Normalize and version external observations without feeding them to dispatch."""

import csv
import io
import json
import re
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .postgres import Postgres

MAX_BYTES = 1_048_576
MAX_ROWS = 2000
MAX_DATASET_ROWS = 10_000
COLUMNS = {
    "source_event_id": ("source_event_id", "event_id", "id"),
    "observed_at": ("observed_at", "timestamp", "datetime", "time"),
    "origin": ("origin", "origin_floor", "from_floor", "floor"),
    "destination": ("destination", "destination_floor", "to_floor"),
    "direction": ("direction", "requested_direction"),
    "count": ("count", "passengers", "passenger_count", "party_size"),
}
REQUIRED = {"source_event_id", "observed_at", "origin"}
DATASET_SCHEMA = """
CREATE TABLE datasets (
    id INTEGER PRIMARY KEY, owner TEXT NOT NULL, source TEXT NOT NULL,
    revision INTEGER NOT NULL, version INTEGER NOT NULL,
    created_at TEXT NOT NULL, archived_at TEXT,
    FOREIGN KEY(owner, revision) REFERENCES scenario_versions(owner, revision)
);
CREATE UNIQUE INDEX datasets_active ON datasets(owner, source) WHERE archived_at IS NULL;
CREATE TABLE imports (
    dataset_id INTEGER REFERENCES datasets(id), version INTEGER NOT NULL,
    filename TEXT NOT NULL, timezone TEXT, sha256 TEXT NOT NULL,
    column_mapping TEXT NOT NULL, added INTEGER NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY (dataset_id, version)
);
CREATE TABLE observations (
    id INTEGER PRIMARY KEY, dataset_id INTEGER REFERENCES datasets(id),
    version INTEGER NOT NULL, row_number INTEGER NOT NULL,
    source_event_id TEXT NOT NULL, observed_at TEXT NOT NULL, origin INTEGER NOT NULL,
    destination INTEGER, direction TEXT NOT NULL, count INTEGER,
    UNIQUE (dataset_id, source_event_id),
    FOREIGN KEY(dataset_id, version) REFERENCES imports(dataset_id, version)
);
CREATE INDEX observations_time ON observations(dataset_id, observed_at, id);
"""


def batches(headers: Iterable, rows: Iterable, first: int):
    headers = list(headers)
    while headers and headers[-1] is None:
        headers.pop()
    if not 0 < len(headers) <= 64:
        raise ValueError("Expected between 1 and 64 columns")
    for number, row in enumerate(rows, first):
        if number - first >= MAX_ROWS:
            raise ValueError(f"Use at most {MAX_ROWS} rows per import")
        values = list(row)
        if any(value not in (None, "") for value in values[len(headers) :]):
            raise ValueError(f"Row {number} has values beyond its headers")
        if any(value not in (None, "") for value in values):
            yield number, list(zip(headers, values, strict=False))


class _ObjectPairs(list):
    """Keep repeated JSON keys visible to the shared column conflict check."""


def read_rows(filename: str, content: bytes) -> list:
    extension = Path(filename).suffix.lower()
    if extension == ".json":
        rows = json.loads(content.decode("utf-8-sig"), object_pairs_hook=_ObjectPairs)
        if type(rows) is not list or len(rows) > MAX_ROWS:
            raise ValueError(f"Expected a JSON array of up to {MAX_ROWS} objects")
        if any(not isinstance(row, _ObjectPairs) or len(row) > 64 for row in rows):
            raise ValueError("Each JSON row must be an object with at most 64 fields")
        return list(enumerate(rows, 1))
    if extension == ".csv":
        reader = csv.reader(io.StringIO(content.decode("utf-8-sig")), strict=True)
        return list(batches(next(reader, []), reader, 2))
    if extension == ".xlsx":
        with ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            if (
                len(members) > 256
                or sum(member.file_size for member in members) > 10 * MAX_BYTES
            ):
                raise ValueError("Excel workbook is too large after decompression")
        workbook = load_workbook(io.BytesIO(content), read_only=True, keep_links=False)
        try:
            sheet = workbook.worksheets[0]
            if sheet.max_column is not None and sheet.max_column > 64:
                raise ValueError("Use at most 64 columns")
            if sheet.max_row is not None and sheet.max_row > MAX_ROWS + 1:
                raise ValueError(f"Use at most {MAX_ROWS} rows per import")
            sheet.reset_dimensions()

            def values():
                for row in sheet.iter_rows():
                    if any(cell.data_type == "f" for cell in row):
                        raise ValueError(
                            "Replace Excel formulas with their values before importing"
                        )
                    yield tuple(cell.value for cell in row)

            values = values()
            return list(batches(next(values, []), values, 2))
        finally:
            workbook.close()
    raise ValueError("Choose CSV, JSON or Excel .xlsx")


def normalize_time(value, zone: ZoneInfo | None) -> str:
    if isinstance(value, str):
        value = value.strip()
        # fromisoformat alone carries offset minutes and drops sub-microseconds.
        if not re.fullmatch(
            r"[0-9]{4}-?[0-9]{2}-?[0-9]{2}[T ][0-9]{2}:?[0-9]{2}"
            r"(?::?[0-9]{2}(?:[.,][0-9]{1,6})?)?"
            r"(?:Z|[+-](?:[01][0-9]|2[0-3])(?::?[0-5][0-9])?)?",
            value,
        ):
            raise ValueError(
                "Use a date and time with a valid offset or local zone and at most six fractional digits"
            )
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime):
        raise TypeError("Expected an ISO 8601 timestamp or Excel datetime")
    if value.tzinfo is None:
        if zone is None:
            raise ValueError("Choose a timezone for timestamps without an offset")
        first = value.replace(tzinfo=zone)
        if first.utcoffset() != value.replace(tzinfo=zone, fold=1).utcoffset():
            raise ValueError(
                "Timestamp crosses a daylight-saving change. Supply its UTC offset."
            )
        value = first
    return (
        value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
    )


def integer(value, label: str) -> int:
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?[0-9]{1,9}", value.strip()):
        return int(value)
    raise ValueError(f"{label} must be an integer")


def normalize(fields: dict, floors: tuple[int, ...], zone: ZoneInfo | None) -> dict:
    identifier = fields.get("source_event_id")
    if type(identifier) is int:
        identifier = str(identifier)
    if not isinstance(identifier, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", identifier.strip()
    ):
        raise ValueError(
            "Source event ID must use 1–128 letters, digits or . _ : - and start with a letter or digit"
        )
    origin = integer(fields.get("origin"), "Origin")
    if origin not in floors:
        raise ValueError("Origin is outside the configured building")
    destination = fields.get("destination")
    destination = (
        None if destination in (None, "") else integer(destination, "Destination")
    )
    direction = fields.get("direction")
    if direction is None:
        direction = ""
    if not isinstance(direction, str):
        raise TypeError("Direction must be up or down")
    direction = direction.strip().lower()
    if destination is not None:
        if destination not in floors or origin == destination:
            raise ValueError("Destination must be a different floor in this building")
        implied = "up" if destination > origin else "down"
        if direction and direction != implied:
            raise ValueError("Direction contradicts destination")
        direction = implied
    if direction not in ("up", "down"):
        raise ValueError("Provide direction or destination")
    if (direction == "up" and origin == floors[-1]) or (
        direction == "down" and origin == floors[0]
    ):
        raise ValueError("Direction points beyond the building")
    count = fields.get("count")
    count = None if count in (None, "") else integer(count, "Passenger count")
    if count is not None and not 1 <= count <= 1000:
        raise ValueError("Passenger count must be 1–1000 when supplied")
    return {
        "source_event_id": identifier.strip(),
        "observed_at": normalize_time(fields.get("observed_at"), zone),
        "origin": origin,
        "destination": destination,
        "direction": direction,
        "count": count,
    }


def preview(
    db: sqlite3.Connection | Postgres,
    owner: str,
    revision: int,
    floors: tuple[int, ...],
    source: str,
    filename: str,
    timezone: str | None,
    content: bytes,
) -> dict:
    try:
        zone = ZoneInfo(timezone) if timezone else None
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError("Choose a valid IANA timezone such as Asia/Kolkata") from error
    try:
        rows = read_rows(filename, content)
    except (
        BadZipFile,
        InvalidFileException,
        KeyError,
        OverflowError,
        TypeError,
        IndexError,
        RecursionError,
        SyntaxError,
        UnicodeError,
        csv.Error,
    ) as error:
        raise ValueError(
            "Could not read file. Check its format and encoding."
        ) from error
    if not rows:
        raise ValueError("The file has no data rows")
    dataset = db.execute(
        "SELECT * FROM datasets WHERE owner=? AND source=? AND archived_at IS NULL",
        (owner, source),
    ).fetchone()
    if dataset and dataset["revision"] != revision:
        raise ValueError(
            "This source uses another scenario revision. Archive it or choose a new source."
        )
    existing = {}
    if dataset:
        existing = {
            row["source_event_id"]: {key: row[key] for key in COLUMNS}
            for row in db.execute(
                "SELECT * FROM observations WHERE dataset_id=?", (dataset["id"],)
            )
        }
    new = []
    duplicates = 0
    errors = []
    mapping = {}
    lookup = {alias: key for key, aliases in COLUMNS.items() for alias in aliases}
    for number, row in rows:
        try:
            fields = {}
            for header, value in row:
                key = lookup.get(
                    re.sub(r"[^a-z0-9]+", "_", str(header).strip().lower()).strip("_")
                )
                if key is None:
                    continue
                if key in fields:
                    raise ValueError(f"Multiple columns map to {key}")
                fields[key] = value
                mapping[str(header)] = key
            if REQUIRED - fields.keys():
                raise ValueError(
                    "Required columns: source_event_id, observed_at, origin"
                )
            observation = normalize(fields, floors, zone)
            identifier = observation["source_event_id"]
            if identifier in existing:
                if existing[identifier] != observation:
                    raise ValueError("Source event ID conflicts with different data")
                duplicates += 1
                continue
            existing[identifier] = observation
            new.append({"row_number": number, **observation})
        except (ValueError, OverflowError, TypeError) as error:
            errors.append({"row": number, "message": str(error)})
    if len(existing) > MAX_DATASET_ROWS:
        raise ValueError(f"A dataset holds up to {MAX_DATASET_ROWS} observations")
    digest = sha256(content).hexdigest()
    dataset_id = dataset["id"] if dataset else None
    version = dataset["version"] if dataset else 0
    token = sha256(
        json.dumps(
            [owner, revision, source, filename, timezone, digest, dataset_id, version]
        ).encode()
    ).hexdigest()
    return {
        "token": token,
        "sha256": digest,
        "dataset_id": dataset_id,
        "version": version,
        "added": len(new),
        "duplicates": duplicates,
        "errors": errors,
        "rows": new,
        "column_mapping": mapping,
    }


def commit(
    db: sqlite3.Connection | Postgres,
    owner: str,
    revision: int,
    source: str,
    filename: str,
    timezone: str | None,
    previewed: dict,
    recorded: str,
) -> dict:
    dataset_id = previewed["dataset_id"]
    version = previewed["version"]
    if previewed["rows"]:
        with db:
            if dataset_id is None:
                dataset_id = db.execute(
                    "INSERT INTO datasets(owner,source,revision,version,created_at,archived_at) VALUES (?, ?, ?, 0, ?, NULL) RETURNING id",
                    (owner, source, revision, recorded),
                ).fetchone()["id"]
            version += 1
            db.execute(
                "INSERT INTO imports VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    dataset_id,
                    version,
                    filename,
                    timezone,
                    previewed["sha256"],
                    json.dumps(previewed["column_mapping"]),
                    previewed["added"],
                    recorded,
                ),
            )
            db.executemany(
                """INSERT INTO observations (dataset_id, version, row_number, source_event_id,
                   observed_at, origin, destination, direction, count)
                   VALUES (:dataset_id, :version, :row_number, :source_event_id, :observed_at, :origin, :destination, :direction, :count)""",
                (
                    {"dataset_id": dataset_id, "version": version, **row}
                    for row in previewed["rows"]
                ),
            )
            db.execute(
                "UPDATE datasets SET version=? WHERE id=?", (version, dataset_id)
            )
    return {
        "id": dataset_id,
        "version": version,
        "added": previewed["added"],
        "duplicates": previewed["duplicates"],
    }

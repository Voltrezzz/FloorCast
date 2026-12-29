"""Convert an authorized, unfiltered FloorCast dataset CSV to observed minutes."""

import csv
import io
import json
from datetime import datetime, timedelta
from hashlib import sha256
from zoneinfo import ZoneInfo

from pydantic import Field

from .calibration import WEEKS, Window, evaluate
from .config import Scenario, Settings
from .datasets import MAX_DATASET_ROWS, normalize
from .field_study import ArchiveRef, Uptime, check_design, config_digest
from .learning import MINUTE


def read_study_json(raw: bytes) -> dict:
    """Reject ambiguous keys at every depth, including in reviewed reports."""

    def unique(pairs: list[tuple[str, object]]) -> dict:
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate JSON field")
        return obj

    result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(result, dict):
        raise TypeError("Expected a JSON object")
    return result


class Study(Settings):
    scenario: Scenario
    archive: ArchiveRef | None = None
    timezone: str
    row_count: int = Field(ge=1, le=MAX_DATASET_ROWS)
    # One list of half-open, fully observed minute ranges per weekly window.
    coverage: tuple[tuple[tuple[int, int], ...], ...] = Field(
        min_length=WEEKS, max_length=WEEKS
    )


def observed(
    manifest: bytes,
    data: bytes,
    *,
    uptime: bytes | None = None,
    check_only: bool = False,
) -> dict:
    # Keep strict JSON validation for tuple fields after checking key uniqueness.
    spec = Study.model_validate_json(
        json.dumps(read_study_json(manifest), allow_nan=False)
    )
    if spec.archive:
        if spec.archive.csv_sha256 != sha256(data).hexdigest():
            raise ValueError("CSV mismatch")
        if spec.archive.config_sha256 != config_digest(
            spec.scenario,
            spec.archive.revision,
            spec.archive.version,
            spec.archive.csv_sha256,
        ):
            raise ValueError("Configuration mismatch")
    if uptime is not None and any(spec.coverage):
        raise ValueError("Choose one coverage source")
    monitoring = Uptime(uptime) if uptime is not None else None
    zone = ZoneInfo(spec.timezone)
    scenario = spec.scenario
    floors = scenario.building.floor_numbers
    length = scenario.demand.minutes
    if length % 15:
        raise ValueError("Window length must be divisible by 15 minutes")
    windows: list[Window] = []
    locations = {}
    for week, ranges in enumerate(spec.coverage):
        start = scenario.demand.start() + timedelta(weeks=week)
        window: Window = [None] * length
        for i in range(length):
            at = start + i * MINUTE
            if (
                at.replace(tzinfo=zone).utcoffset()
                != at.replace(tzinfo=zone, fold=1).utcoffset()
            ):
                raise ValueError(
                    "Choose a window without ambiguous or nonexistent minutes"
                )
            locations[at] = (week, i)
            if monitoring and monitoring.covers(at.replace(tzinfo=zone)):
                window[i] = (0,) * len(floors)
        for left, right in ranges:
            if not 0 <= left < right <= length or any(
                row is not None for row in window[left:right]
            ):
                raise ValueError("Invalid or overlapping coverage ranges")
            window[left:right] = [(0,) * len(floors)] * (right - left)
        windows.append(window)

    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")), strict=True)
    fields = reader.fieldnames or []
    required = {"source_event_id", "observed_at", "origin"}
    if not required.issubset(fields) or len(fields) != len(set(fields)):
        raise ValueError("Invalid dataset CSV header")
    seen = set()
    versions = set()
    outside = censored = 0
    for row in reader:
        if len(seen) >= spec.row_count:
            raise ValueError("Row count exceeds expected dataset size")
        if None in row or None in row.values():
            raise ValueError("Malformed dataset row")
        try:
            call = normalize(row, floors, None)
            local = datetime.fromisoformat(call["observed_at"]).astimezone(zone)
        except OverflowError:
            raise ValueError(
                f"Timestamp out of range at row {reader.line_num}"
            ) from None
        if spec.archive:
            versions.add(row.get("version"))
        identifier = call["source_event_id"]
        if identifier in seen:
            raise ValueError("Duplicate source event")
        seen.add(identifier)
        minute = local.replace(second=0, microsecond=0, tzinfo=None)
        if minute not in locations:
            outside += 1
            continue
        week, i = locations[minute]
        counts = windows[week][i]
        if counts is None:
            censored += 1
            continue
        origin = floors.index(call["origin"])
        windows[week][i] = tuple(n + (j == origin) for j, n in enumerate(counts))
    if spec.archive and versions != {
        str(v) for v in range(1, spec.archive.version + 1)
    }:
        raise ValueError("Incomplete archive versions")
    if len(seen) != spec.row_count:
        raise ValueError("Row count mismatch. Check dataset pagination and filters")
    provenance = {
        "manifest_sha256": sha256(manifest).hexdigest(),
        "csv_sha256": sha256(data).hexdigest(),
        "rows": len(seen),
    }
    if spec.archive:
        provenance["archive"] = spec.archive.model_dump()
    if uptime is not None:
        provenance["uptime_sha256"] = sha256(uptime).hexdigest()
    if outside + censored == len(seen):
        raise ValueError("No calls matched observed windows. Check dates and timezone")
    if check_only:
        return {
            "source": "supplied",
            "check_only": True,
            **provenance,
            **check_design(windows),
        }
    return {
        "source": "supplied",
        **provenance,
        "outside_windows": outside,
        "censored": censored,
        **evaluate(scenario, windows),
    }

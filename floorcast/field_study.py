"""Prepare private study inputs and assess exposure without fitting a model."""

import csv
import io
import json
import re
from bisect import bisect_right
from datetime import UTC, datetime
from hashlib import sha256
from zipfile import ZipFile

from pydantic import Field

from .calibration import HISTORY, HORIZONS, SPLITS, WEEKS, Window, radius_rank
from .config import Scenario, Settings
from .datasets import MAX_DATASET_ROWS
from .learning import MINUTE


class ArchiveRef(Settings):
    revision: int = Field(ge=1)
    version: int = Field(ge=1, le=MAX_DATASET_ROWS)
    csv_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    config_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


def config_digest(
    scenario: Scenario, revision: int, version: int, csv_hash: str
) -> str:
    # Only the observation window can be changed in the exported scenario.
    config = scenario.model_dump(
        mode="json", exclude={"demand": {"starts_at", "minutes"}}
    )
    return sha256(
        json.dumps([revision, version, csv_hash, config], sort_keys=True).encode()
    ).hexdigest()


def study_zip(
    scenario: Scenario, revision: int, version: int, rows: int, data: bytes
) -> bytes:
    csv_hash = sha256(data).hexdigest()
    archive = ArchiveRef(
        revision=revision,
        version=version,
        csv_sha256=csv_hash,
        config_sha256=config_digest(scenario, revision, version, csv_hash),
    )
    config = scenario.model_dump(mode="json")
    # The simulation calendar and import time zone do not establish recording time.
    config["demand"].update(starts_at="", minutes=None)
    template = {
        "timezone": "",
        "coverage": [[] for _ in range(WEEKS)],
        "row_count": rows,
        "archive": archive.model_dump(),
        "scenario": config,
    }
    output = io.BytesIO()
    with ZipFile(output, "w") as package:
        package.writestr("study.json", json.dumps(template, indent=2))
        package.writestr("calls.csv", data)
        package.writestr("uptime.csv", "started_at,ended_at\n")
        package.writestr(
            "README.txt",
            """Private FloorCast study. Keep all files outside Git.
Check the unfiltered row count and building revision against the archive.
In study.json enter timezone (IANA), scenario.demand.starts_at (local YYYY-MM-DDTHH:MM)
and minutes (a multiple of 15). Freeze the window before inspecting outcomes.
Fill uptime.csv from independent records of uninterrupted monitoring of all floors.
Use one start,end pair per interval with ISO offsets. Never infer uptime from calls.
Save the CSV without modifying calls.csv. From the repository run
.venv/bin/python -m scripts.calibrate --observed PATH/study.json PATH/calls.csv --uptime PATH/uptime.csv --check-only
See docs/FIELD_STUDY.md before scoring.
""",
        )
    return output.getvalue()


def recording_time(value: str) -> datetime:
    # fromisoformat normalizes malformed offsets and truncates sub-microseconds.
    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:[.][0-9]{1,6})?)?"
        r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
        value,
    ):
        raise ValueError(
            "Expected an offset timestamp with at most six fractional digits"
        )
    return datetime.fromisoformat(value).astimezone(UTC)


class Uptime:
    """Union contiguous or overlapping spans in absolute time before checking minutes."""

    def __init__(self, data: bytes):
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig")), strict=True)
        if next(reader, None) != ["started_at", "ended_at"]:
            raise ValueError("Invalid uptime header")
        spans = []
        for row in reader:
            start, end = (recording_time(value) for value in row)
            if start >= end:
                raise ValueError("Expected increasing times with UTC offsets")
            spans.append((start, end))
        if not spans:
            raise ValueError("No monitoring intervals")
        self.starts: list[datetime] = []
        self.ends: list[datetime] = []
        for start, end in sorted(spans):
            if self.ends and start <= self.ends[-1]:
                self.ends[-1] = max(self.ends[-1], end)
            else:
                self.starts.append(start)
                self.ends.append(end)

    def covers(self, at: datetime) -> bool:
        instant = at.astimezone(UTC)
        index = bisect_right(self.starts, instant) - 1
        return index >= 0 and self.ends[index] >= instant + MINUTE


def check_design(windows: list[Window]) -> dict:
    """Report missing target and history blocks without looking at count values."""
    exposure = [sum(row is not None for row in w) for w in windows]
    length = len(windows[0])
    horizons = {}
    for span in HORIZONS:
        blocks = [
            [None not in w[i : i + span] for i in range(0, length, span)]
            for w in windows
        ]
        details = {}
        for week, split in enumerate(SPLITS, HISTORY):
            fallback = sum(
                ok and not all(past[i] for past in blocks[week - HISTORY : week])
                for i, ok in enumerate(blocks[week])
            )
            details[split] = {"complete": sum(blocks[week]), "fallback": fallback}
        n = details["calibration"]["complete"]
        horizons[str(span)] = {
            "possible": length // span,
            "radius_available": radius_rank(n) <= n,
            **details,
        }
    return {
        "observed_minutes": exposure,
        "complete_design": all(n == length for n in exposure)
        and all(h["radius_available"] for h in horizons.values()),
        "horizons": horizons,
    }

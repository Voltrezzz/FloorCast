"""Transactional archive for one FloorCast server."""

import json
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
from heapq import merge
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import TypeAdapter

from .config import Scenario
from .datasets import normalize_time
from .forecast import MINUTE_MS, HistoryRows
from .maintenance import MaintenanceCommand
from .postgres import Postgres
from .viewer import Viewer

CONTROL = TypeAdapter(MaintenanceCommand)

SCHEMA = """
CREATE TABLE scenario_versions (
    owner TEXT NOT NULL, revision INTEGER NOT NULL,
    scenario TEXT NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY(owner, revision)
);
CREATE TABLE runs (
    id INTEGER PRIMARY KEY,
    owner TEXT NOT NULL, revision INTEGER NOT NULL,
    time_ms INTEGER NOT NULL, cursor INTEGER NOT NULL, speed INTEGER NOT NULL,
    state TEXT NOT NULL, recorded_at TEXT NOT NULL,
    FOREIGN KEY(owner, revision) REFERENCES scenario_versions(owner, revision)
);
CREATE INDEX runs_owner ON runs(owner, id);
CREATE TABLE run_inputs (
    run_id INTEGER REFERENCES runs(id), request_id TEXT NOT NULL,
    time_ms INTEGER NOT NULL, origin INTEGER NOT NULL,
    destination INTEGER NOT NULL, count INTEGER NOT NULL,
    PRIMARY KEY(run_id, request_id)
);
CREATE TABLE run_events (
    run_id INTEGER REFERENCES runs(id), seq INTEGER NOT NULL,
    time_ms INTEGER NOT NULL, family TEXT NOT NULL, kind TEXT NOT NULL,
    source TEXT NOT NULL, floor INTEGER NOT NULL,
    observed TEXT NOT NULL, private TEXT NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY(run_id, seq)
);
"""


def timestamp() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def owner_key(cookie: str) -> str:
    return sha256(cookie.encode()).hexdigest()


class Archive:
    def __init__(self, path: Path | str):
        if str(path).startswith(("postgresql://", "postgres://")):
            self.db = Postgres(str(path))
            return
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            from .datasets import DATASET_SCHEMA

            self.db.executescript(
                "BEGIN IMMEDIATE;\n"
                + SCHEMA
                + DATASET_SCHEMA
                + "PRAGMA user_version=1;\nCOMMIT;"
            )
            version = 1
        if version == 1:
            self.db.executescript("""
                BEGIN IMMEDIATE;
                ALTER TABLE run_inputs ADD COLUMN role TEXT NOT NULL DEFAULT 'passenger';
                ALTER TABLE run_inputs ADD COLUMN service_group TEXT;
                ALTER TABLE run_inputs ADD COLUMN urgent INTEGER NOT NULL DEFAULT 0;
                ALTER TABLE run_inputs ADD COLUMN load_kg INTEGER;
                PRAGMA user_version=2;
                COMMIT;
            """)
            version = 2
        if version == 2:
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE demand_models (
                    run_id INTEGER PRIMARY KEY REFERENCES runs(id),
                    parameters TEXT NOT NULL,
                    forecast TEXT NOT NULL
                );
                PRAGMA user_version=3;
                COMMIT;
            """)
            version = 3
        if version == 3:
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE run_controls (
                    run_id INTEGER REFERENCES runs(id), seq INTEGER NOT NULL,
                    time_ms INTEGER NOT NULL, after_requests INTEGER NOT NULL,
                    command TEXT NOT NULL, PRIMARY KEY(run_id, seq)
                );
                PRAGMA user_version=4;
                COMMIT;
            """)
        elif version != 4:
            raise RuntimeError("Unsupported FloorCast database version")

        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS experiments (
                id INTEGER PRIMARY KEY, owner TEXT NOT NULL, recorded_at TEXT NOT NULL,
                building TEXT NOT NULL, report TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS experiments_owner ON experiments(owner,id);
        """)

    def close(self) -> None:
        self.db.close()

    def training_rows(self, key: str, scenario: Scenario) -> HistoryRows:
        """Pin an owner-scoped import prefix and read only pre-run origins."""
        history = scenario.learning.history
        if history is None:
            return ()
        row = self.db.execute(
            """
            SELECT scenario FROM datasets
            JOIN scenario_versions USING(owner, revision)
            WHERE datasets.owner=? AND datasets.id=? AND datasets.version>=?
        """,
            (owner_key(key), history.dataset_id, history.version),
        ).fetchone()
        if row is None:
            raise ValueError("No matching dataset version in this session")
        building = Scenario.model_validate_json(row["scenario"]).building
        if (building.category, building.name, building.floors) != (
            scenario.building.category,
            scenario.building.name,
            scenario.building.floors,
        ):
            raise ValueError(
                "Use history from the same building and floor configuration"
            )
        try:
            zone = ZoneInfo(history.timezone)
            cutoff = normalize_time(scenario.demand.start(), zone)
            rows = self.db.execute(
                """
                SELECT observed_at, origin FROM observations
                WHERE dataset_id=? AND version<=? AND observed_at<?
                ORDER BY observed_at,id
            """,
                (history.dataset_id, history.version, cutoff),
            )
            # Sort again by wall time across a possible autumn clock change.
            return tuple(
                sorted(
                    (
                        datetime.fromisoformat(r["observed_at"])
                        .astimezone(zone)
                        .replace(tzinfo=None),
                        r["origin"],
                    )
                    for r in rows
                )
            )
        except (ZoneInfoNotFoundError, OverflowError, ValueError) as error:
            raise ValueError(
                "Check the building time zone and choose an unambiguous start time"
            ) from error

    def _update_run(
        self, owner: str, run_id: int | None, run: Viewer, new: bool
    ) -> None:
        state = (
            "complete" if not run.can_play else "running" if run.running else "paused"
        )
        updated = self.db.execute(
            "UPDATE runs SET time_ms=?, cursor=?, speed=?, state=? WHERE id=? AND owner=? AND cursor=? AND time_ms=? AND id=(SELECT MAX(id) FROM runs WHERE owner=?)",
            (
                run.sim.now,
                run.cursor,
                run.speed,
                state,
                run_id,
                owner,
                0 if new else run.saved_cursor,
                0 if new else run.saved_ms,
                owner,
            ),
        )
        if updated.rowcount != 1:
            raise RuntimeError("Checkpoint cursor changed")

    def save(self, key: str, run: Viewer, *, new: bool = False) -> None:
        owner = owner_key(key)
        recorded = timestamp()
        run_id = run.run_id
        model_due = (
            new
            or bool(run.uncommitted)
            or run.sim.now // MINUTE_MS != run.saved_ms // MINUTE_MS
            # An offline clock tick marks the open bin partially unobserved
            # even if no simulation event occurred since the minute boundary.
            or (
                not run.forecast.online
                and run.saved_ms % MINUTE_MS == 0
                and run.sim.now > run.saved_ms
            )
        )
        if isinstance(self.db, Postgres) and not (
            model_due or run.inputs or run.controls
        ):
            # PostgreSQL autocommit makes this single guarded statement atomic.
            self._update_run(owner, run_id, run, new)
            run.saved_cursor = run.cursor
            run.saved_ms = run.sim.now
            return
        with self.db:
            if new:
                if run_id is not None:
                    changed = self.db.execute(
                        """UPDATE runs SET state=CASE WHEN state='complete' THEN state ELSE 'replaced' END
                           WHERE owner=? AND id=? AND cursor=? AND time_ms=?
                           AND id=(SELECT MAX(id) FROM runs WHERE owner=?)""",
                        (owner, run_id, run.saved_cursor, run.saved_ms, owner),
                    )
                    if changed.rowcount != 1:
                        raise RuntimeError("Checkpoint cursor changed")
                elif self.db.execute(
                    "SELECT 1 FROM runs WHERE owner=? LIMIT 1", (owner,)
                ).fetchone():
                    raise RuntimeError("Checkpoint cursor changed")
                inserted = self.db.execute(
                    "INSERT INTO scenario_versions VALUES (?, ?, ?, ?) ON CONFLICT(owner, revision) DO NOTHING",
                    (owner, run.revision, run.scenario.model_dump_json(), recorded),
                )
                if not inserted.rowcount:
                    saved = self.db.execute(
                        "SELECT scenario FROM scenario_versions WHERE owner=? AND revision=?",
                        (owner, run.revision),
                    ).fetchone()
                    if Scenario.model_validate_json(saved["scenario"]) != run.scenario:
                        raise RuntimeError("Conflicting scenario revision")
                run_id = self.db.execute(
                    "INSERT INTO runs(owner,revision,time_ms,cursor,speed,state,recorded_at) VALUES (?, ?, 0, 0, 1, 'paused', ?) RETURNING id",
                    (owner, run.revision, recorded),
                ).fetchone()["id"]
            self.db.executemany(
                "INSERT INTO run_inputs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    (
                        run_id,
                        r.request_id,
                        r.time_ms,
                        r.origin,
                        r.destination,
                        r.count,
                        r.role,
                        r.group,
                        int(r.urgent),
                        r.load_kg,
                    )
                    for r in run.inputs
                ),
            )
            self.db.executemany(
                "INSERT INTO run_controls VALUES (?, ?, ?, ?, ?)",
                (
                    (run_id, seq, at, after_requests, command.model_dump_json())
                    for seq, (at, after_requests, command) in enumerate(
                        run.controls, run.control_count - len(run.controls)
                    )
                ),
            )
            self.db.executemany(
                "INSERT INTO run_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    (
                        run_id,
                        e.seq,
                        e.time_ms,
                        e.source
                        if e.source in {"parking", "maintenance", "sensor"}
                        else "demand"
                        if e.kind == "arrival"
                        else "service",
                        e.kind,
                        e.source,
                        public["floor"] if public["floor"] is not None else -6,
                        json.dumps(public),
                        json.dumps(asdict(e)),
                        recorded,
                    )
                    for e, public in run.uncommitted
                ),
            )
            if model_due:
                self.db.execute(
                    """
                    INSERT INTO demand_models VALUES (?, ?, ?)
                    ON CONFLICT(run_id) DO UPDATE SET
                      parameters=excluded.parameters,forecast=excluded.forecast
                """,
                    (
                        run_id,
                        json.dumps(run.forecast.checkpoint()),
                        json.dumps(run.forecast.snapshot()),
                    ),
                )
            self._update_run(owner, run_id, run, new)
        run.saved_cursor = run.cursor
        run.run_id = run_id
        run.saved_ms = run.sim.now
        run.inputs.clear()
        run.controls.clear()
        run.uncommitted.clear()

    def restore(self, key: str, now: int) -> Viewer | None:
        row = self.db.execute(
            """
            SELECT runs.*, scenario_versions.scenario
            FROM runs JOIN scenario_versions USING(owner, revision)
            WHERE owner=? ORDER BY id DESC LIMIT 1
            """,
            (owner_key(key),),
        ).fetchone()
        if row is None:
            return None
        run = Viewer(now)
        scenario = Scenario.model_validate_json(row["scenario"])
        run.configure(now, scenario, self.training_rows(key, scenario))
        requests = self.db.execute(
            "SELECT * FROM run_inputs WHERE run_id=? ORDER BY CAST(substr(request_id,8) AS BIGINT)",
            (row["id"],),
        )
        controls = self.db.execute(
            "SELECT * FROM run_controls WHERE run_id=? ORDER BY seq", (row["id"],)
        )
        # Each command records how many manual requests preceded it. This
        # interleaves all inputs even when several were accepted at the same tick.
        for _, is_request, entry in merge(
            ((int(e["request_id"].removeprefix("manual-")), True, e) for e in requests),
            ((e["after_requests"], False, e) for e in controls),
            key=lambda item: item[:2],
        ):
            run.advance_to(entry["time_ms"])
            if run.sim.now != entry["time_ms"]:
                raise RuntimeError("Saved input is outside replay time")
            if not is_request:
                run.maintain(CONTROL.validate_json(entry["command"]))
                continue
            run.add(
                entry["origin"],
                entry["destination"],
                entry["count"],
                role=entry["role"],
                group=entry["service_group"],
                urgent=bool(entry["urgent"]),
                load_kg=entry["load_kg"],
            )
            if run.inputs[-1].request_id != entry["request_id"]:
                raise RuntimeError("Saved input ordering differs from replay")
        run.advance_to(row["time_ms"])
        saved = self.db.execute(
            "SELECT private, observed FROM run_events WHERE run_id=? ORDER BY seq",
            (row["id"],),
        ).fetchall()
        if run.sim.now != row["time_ms"] or [
            (asdict(event), public) for event, public in run.uncommitted
        ] != [
            (
                {"car_id": None, "reason": None, **json.loads(event["private"])},
                json.loads(event["observed"]),
            )
            for event in saved
        ]:
            raise RuntimeError("Saved simulation events differ from replay")
        # As with the simulator, restore by replay and verify the saved parameters.
        # Pre-v3 runs have no model record until the first new observation.
        model = self.db.execute(
            "SELECT parameters,forecast FROM demand_models WHERE run_id=?", (row["id"],)
        ).fetchone()
        if model is None and isinstance(self.db, Postgres):
            raise RuntimeError("Missing model checkpoint")
        if model and (
            json.loads(model["parameters"]) != run.forecast.checkpoint()
            or json.loads(model["forecast"]) != run.forecast.snapshot()
        ):
            raise RuntimeError("Saved demand model differs from replay")
        run.run_id = row["id"]
        run.saved_ms = row["time_ms"]
        run.revision = row["revision"]
        run.cursor = run.saved_cursor = row["cursor"]
        run.speed = row["speed"]
        run.inputs.clear()
        run.controls.clear()
        run.uncommitted.clear()
        if row["state"] == "running":
            self.save(key, run)
        return run

    def history(self, key: str) -> dict:
        owner = owner_key(key)
        return {
            "scenarios": [
                {
                    "revision": row["revision"],
                    "name": json.loads(row["scenario"])["building"]["name"],
                    "recorded_at": row["recorded_at"],
                }
                for row in self.db.execute(
                    "SELECT * FROM scenario_versions WHERE owner=? ORDER BY revision DESC",
                    (owner,),
                )
            ],
            "runs": [
                dict(row)
                for row in self.db.execute(
                    """SELECT id, revision, state, time_ms, recorded_at,
                        CASE WHEN EXISTS(SELECT 1 FROM demand_models WHERE run_id=runs.id) THEN 1 ELSE 0 END AS has_forecast,
                        (SELECT COUNT(*) FROM run_events WHERE run_id=runs.id) AS event_count
                        FROM runs WHERE owner=? ORDER BY id DESC""",
                    (owner,),
                )
            ],
        }

    def run_events(
        self,
        key: str,
        run_id: int,
        *,
        after: int = -1,
        floor: int | None = None,
        kind: str | None = None,
        source: str | None = None,
        limit: int = 100,
    ) -> list[dict] | None:
        if not self.db.execute(
            "SELECT 1 FROM runs WHERE id=? AND owner=?", (run_id, owner_key(key))
        ).fetchone():
            return None
        return [
            {
                **json.loads(row["observed"]),
                "source": row["source"],
                "family": row["family"],
                "recorded_at": row["recorded_at"],
            }
            for row in self.db.execute(
                """SELECT observed, source, family, recorded_at FROM run_events
                   WHERE run_id=? AND seq>? AND (CAST(? AS TEXT) IS NULL OR floor=?)
                   AND (CAST(? AS TEXT) IS NULL OR kind=?) AND (CAST(? AS TEXT) IS NULL OR source=?)
                   ORDER BY seq LIMIT ?""",
                (run_id, after, floor, floor, kind, kind, source, source, limit),
            )
        ]

"""PostgreSQL implementation of the archive's small connection interface."""

import re
from pathlib import Path
from time import sleep

import psycopg
from psycopg.rows import dict_row


def parameters(statement: str) -> str:
    # Only internal SQL templates reach this function. Values stay bound.
    return re.sub(r":(\w+)", r"%(\1)s", statement.replace("?", "%s"))


class Postgres:
    def __init__(self, url: str):
        self.url = url
        self.connection = self.connect()
        self.transaction = None
        try:
            with self:
                self.execute(
                    "CREATE TABLE IF NOT EXISTS floorcast_schema (version bigint PRIMARY KEY)"
                )
                row = self.execute("SELECT version FROM floorcast_schema").fetchone()
                if row is None:
                    self.connection.execute(
                        Path(__file__).with_suffix(".sql").read_text()
                    )
                    self.execute("INSERT INTO floorcast_schema VALUES (1)")
                elif row["version"] != 1:
                    raise RuntimeError("Unsupported FloorCast PostgreSQL schema")
                self.execute("""CREATE TABLE IF NOT EXISTS mutation_log (
                    owner TEXT NOT NULL, request_key TEXT NOT NULL, actor TEXT NOT NULL,
                    method TEXT NOT NULL, path TEXT NOT NULL, recorded_at TEXT NOT NULL,
                    status INTEGER, PRIMARY KEY(owner, request_key)
                )""")

        except Exception:
            self.close()
            raise

    def connect(self):
        connection = psycopg.connect(
            self.url,
            autocommit=True,
            row_factory=dict_row,
            connect_timeout=10,
            options="-c statement_timeout=10000 -c lock_timeout=3000",
            keepalives_idle=30,
            keepalives_interval=10,
            keepalives_count=3,
        )

        try:
            # Session lock is held until disconnect, including across commits.
            # A disconnect can return before PostgreSQL releases its session lock.
            # Allow one short grace period, then still refuse a concurrent writer.
            query = "SELECT pg_try_advisory_lock(hashtext('floorcast.archive')) AS held"
            if not connection.execute(query).fetchone()["held"]:
                sleep(0.05)
                if not connection.execute(query).fetchone()["held"]:
                    raise psycopg.OperationalError(
                        "Another FloorCast worker owns this database"
                    )
            return connection
        except Exception:
            connection.close()
            raise

    def ready(self):
        if self.connection.closed and self.transaction is None:
            self.connection = self.connect()

    def __enter__(self):
        self.ready()
        tx = self.connection.transaction()
        tx.__enter__()
        self.transaction = tx
        return self

    def __exit__(self, *exc):
        tx, self.transaction = self.transaction, None
        return tx.__exit__(*exc)

    def execute(self, statement: str, values=()):
        self.ready()
        return self.connection.execute(parameters(statement), values)

    def executemany(self, statement: str, rows):
        with self.connection.cursor() as cursor:
            cursor.executemany(parameters(statement), rows)

    def close(self):
        self.connection.close()

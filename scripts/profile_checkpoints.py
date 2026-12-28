"""Measure synchronous writes on a dedicated local PostgreSQL test socket."""

import json
import os
import select
import socket
import tempfile
import threading
import time
from contextlib import contextmanager
from math import ceil
from pathlib import Path
from secrets import token_urlsafe
from statistics import median
from urllib.parse import urlencode

from psycopg.conninfo import conninfo_to_dict

from floorcast.storage import Archive
from floorcast.viewer import Viewer


@contextmanager
def delayed_archive(url: str, delay_ms: int):
    """Delay each server reply chunk on a private local Unix socket."""
    config = conninfo_to_dict(url)
    host = config.get("host", "")
    port = config.get("port", "5432")
    if (
        not port.isdecimal()
        or not 1 <= int(port) <= 65535
        or os.getenv("PGHOSTADDR")
        or os.getenv("PGSERVICE")
        or config.get("dbname") != "postgres"
        or not host.startswith("/")
        or "hostaddr" in config
        or "service" in config
    ):
        raise ValueError("Use a dedicated local PostgreSQL Unix socket directory")
    filename = ".s.PGSQL." + config.get("port", "5432")
    with (
        tempfile.TemporaryDirectory() as directory,
        socket.socket(socket.AF_UNIX) as listener,
    ):
        listener.bind(str(Path(directory) / filename))
        listener.listen(1)
        listener.settimeout(10)

        def relay():
            client, _ = listener.accept()
            with client, socket.socket(socket.AF_UNIX) as server:
                server.connect(str(Path(host) / filename))
                while True:
                    readable, _, _ = select.select([client, server], [], [], 15)
                    if not readable:
                        return
                    for sender in readable:
                        data = sender.recv(65536)
                        if not data:
                            return
                        if sender is server and delay_ms:
                            time.sleep(delay_ms / 1000)
                        (client if sender is server else server).sendall(data)

        thread = threading.Thread(target=relay, daemon=True)
        thread.start()
        options = {"host": directory, "port": port}
        if "user" in config:
            options["user"] = config["user"]
        archive = Archive("postgresql:///postgres?" + urlencode(options))
        try:
            yield archive
        finally:
            archive.close()
            thread.join(10)


def profile(url: str, delay_ms: int, sessions: int) -> dict:
    with delayed_archive(url, delay_ms) as archive:
        runs = [(token_urlsafe(), Viewer(0)) for _ in range(sessions)]
        for key, run in runs:
            archive.save(key, run, new=True)
        times = []
        for step in range(1, 31):
            for _, run in runs:
                run.advance_to(step * 10)
                assert not run.uncommitted
            start = time.perf_counter()
            for key, run in runs:
                archive.save(key, run)
            times.append((time.perf_counter() - start) * 1000)
        for key, run in runs:
            restored = archive.restore(key, 0)
            assert restored.snapshot() == run.snapshot()
        return {
            "reply_delay_ms": delay_ms,
            "sessions": sessions,
            "samples": len(times),
            "batch_median_ms": median(times),
            "batch_p95_ms": sorted(times)[ceil(0.95 * len(times)) - 1],
        }


if __name__ == "__main__":
    print(
        json.dumps(
            [
                profile(os.environ["FLOORCAST_TEST_POSTGRES"], delay, n)
                for delay in (0, 10)
                for n in (1, 4)
            ],
            indent=2,
        )
    )

import csv
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean, median

from floorcast.config import Scenario
from floorcast.datasets import COLUMNS, normalize
from scripts.make_dataset import (
    END,
    EVENTS,
    FLOORS,
    HEADER,
    HOLIDAYS,
    SEED,
    START,
    TRAIN_END,
    VALIDATION_END,
    office,
    write_calls,
)

DATA = Path(__file__).resolve().parents[1] / "data"


def test_committed_fixture_reproduces_and_seed_varies(tmp_path):
    first = tmp_path / "calls.csv"
    second = tmp_path / "other.csv"
    assert write_calls(first, SEED) > 10_000
    assert first.read_bytes() == (DATA / "calls.csv").read_bytes()
    write_calls(second, SEED + 1)

    # Compare the traffic itself, excluding the seed-scoped identifiers.
    def traffic(path):
        with path.open() as stream:
            return [row[1:] for row in list(csv.reader(stream))[1:]]

    assert traffic(first) != traffic(second)
    scenario = Scenario.model_validate_json((DATA / "office.json").read_bytes())
    assert scenario == office()
    assert scenario.building.floor_numbers == FLOORS
    assert len(scenario.building.fleet) == 2


def test_valid_rows_and_chronological_splits():
    counts = Counter()
    identifiers = set()
    party_sizes = set()
    last = START
    with (DATA / "calls.csv").open() as stream:
        rows = csv.DictReader(stream)
        assert tuple(rows.fieldnames) == HEADER
        for row in rows:
            values = {
                key: next(row[name] for name in aliases if name in row)
                for key, aliases in COLUMNS.items()
            }
            call = normalize(values, FLOORS, None)
            at = datetime.fromisoformat(row["timestamp"])
            assert last <= at < END
            assert at.utcoffset() == timedelta(minutes=330)
            assert call["source_event_id"] not in identifiers
            identifiers.add(call["source_event_id"])
            party_sizes.add(call["count"])
            counts[
                "train"
                if at < TRAIN_END
                else "validation"
                if at < VALIDATION_END
                else "test"
            ] += 1
            last = at
    assert counts["train"] > counts["validation"] > 0
    assert counts["test"] > 0
    assert party_sizes == {1, 2, 3, 4}


def test_rush_shift_and_quiet_days():
    totals = Counter()
    exits = {11: [], 12: []}
    event_calls = Counter()
    with (DATA / "calls.csv").open() as stream:
        for row in csv.DictReader(stream):
            at = datetime.fromisoformat(row["timestamp"])
            day = (at.date() - START.date()).days
            totals[day] += 1
            week = day // 7 + 1
            if (
                week in exits
                and day % 7 < 5
                and day not in HOLIDAYS
                and row["origin"] == "5"
                and row["destination"] == "0"
                and 16 <= at.hour < 19
            ):
                exits[week].append(at.hour * 60 + at.minute)
            if row["origin"] == "0" and row["destination"] == "8" and at.hour == 15:
                event_calls[day] += 1

    assert 18 * 60 <= median(exits[11]) < 18 * 60 + 20
    assert 17 * 60 <= median(exits[12]) < 17 * 60 + 20
    assert mean(totals[d] for d in range(84) if d % 7 >= 5) < 0.15 * mean(
        totals.values()
    )
    assert max(totals[d] for d in HOLIDAYS) < 0.15 * mean(totals.values())
    assert min(event_calls[d] for d in EVENTS) > max(
        event_calls[d] for d in range(84) if d not in EVENTS
    )

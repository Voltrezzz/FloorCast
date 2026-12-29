"""Generate the seeded twelve-week FloorCast office study."""

import argparse
import csv
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from random import Random

from floorcast.config import Building, Demand, Elevator, Floor, Scenario

SEED = 42
START = datetime(2026, 1, 5, tzinfo=timezone(timedelta(minutes=330)))
WEEKS = 12
TRAIN_END = START + timedelta(weeks=8)
VALIDATION_END = START + timedelta(weeks=10)
END = START + timedelta(weeks=WEEKS)
FLOORS = tuple(range(10))
OFFICES = FLOORS[1:]
HOLIDAYS = {21, 58, 73}
EVENTS = {17, 45, 71}
HEADER = (
    "event_id",
    "timestamp",
    "origin",
    "destination",
    "direction",
    "passenger_count",
)

Trip = tuple[int, int, int, int]


def office() -> Scenario:
    return Scenario(
        building=Building(
            name="Recurring rush office",
            category="office",
            engine="collective",
            floors=tuple(
                Floor(
                    number=n,
                    purpose="Workspace" if n else "Lobby",
                    occupants=24 if n else 0,
                )
                for n in FLOORS
            ),
            cars=(Elevator(capacity=8), Elevator(capacity=8, start=5)),
        ),
        demand=Demand(
            mode="hybrid",
            starts_at="2026-01-05T00:00",
            minutes=1440,
            trips_per_person_hour=0,
        ),
    )


def arrivals(rng: Random, start: int, duration: int, rate: float) -> Iterator[int]:
    elapsed = rng.expovariate(rate / 60)
    while elapsed < duration * 60:
        yield start * 60 + int(elapsed)
        elapsed += rng.expovariate(rate / 60)


def trips(rng: Random, day: int) -> list[Trip]:
    records = []

    def add(
        start: int,
        duration: int,
        rate: float,
        origins: tuple[int, ...],
        destinations: tuple[int, ...],
    ) -> None:
        for second in arrivals(rng, start, duration, rate):
            origin = rng.choice(origins)
            destination = rng.choice(tuple(n for n in destinations if n != origin))
            # One row is one call. Group size is drawn independently of timing.
            people = rng.choices((1, 2, 3, 4), weights=(78, 16, 5, 1))[0]
            records.append((second, origin, destination, people))

    quiet = day % 7 >= 5 or day in HOLIDAYS
    add(0, 1440, 0.012 if quiet else 0.05, FLOORS, FLOORS)
    if not quiet:
        scale = rng.uniform(0.85, 1.15)
        add(8 * 60 + 30 + rng.randint(-10, 10), 60, 1.8 * scale, (0,), OFFICES)
        add(12 * 60 + rng.randint(-10, 10), 35, 1.4 * scale, OFFICES, (0,))
        add(13 * 60 + rng.randint(-10, 10), 40, 1.2 * scale, (0,), OFFICES)
        # Jitter applies to the start of each day's rush, with a one-hour
        # schedule change confined to the second test week.
        rush = (17 if day >= 77 else 18) * 60 + rng.randint(-10, 10)
        add(rush, 20, 2.2 * scale, (5,), (0,))
        add(17 * 60 + 30, 60, 0.7 * scale, tuple(n for n in OFFICES if n != 5), (0,))
        if day in EVENTS:
            add(15 * 60, 25, 1.8, (0,), (8,))
            add(16 * 60, 25, 1.8, (8,), (0,))
    return sorted(records)


def write_calls(path: Path, seed: int) -> int:
    rng = Random(seed)
    count = 0
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        for day in range(WEEKS * 7):
            midnight = START + timedelta(days=day)
            for second, origin, destination, people in trips(rng, day):
                count += 1
                writer.writerow(
                    (
                        f"office-{seed}-{count:06d}",
                        (midnight + timedelta(seconds=second)).isoformat(
                            timespec="seconds"
                        ),
                        origin,
                        destination,
                        "up" if destination > origin else "down",
                        people,
                    )
                )
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--output-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    if not 0 <= args.seed < 2**32:
        parser.error("--seed must be an unsigned 32-bit integer")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    count = write_calls(args.output_dir / "calls.csv", args.seed)
    (args.output_dir / "office.json").write_text(
        office().model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote {count:,} simulated calls for seed {args.seed}")


if __name__ == "__main__":
    main()

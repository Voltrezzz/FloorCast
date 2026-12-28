"""Paired, synthetic idle parking comparison. Run with python -m scripts.compare_parking."""

import json

from floorcast.config import Building, Demand, Elevator, Floor, Parking, Scenario
from floorcast.viewer import Viewer

POLICIES = ("last", "lobby", "immediate", "fixed", "adaptive")
SEEDS = (17, 42, 91)


def scenario(profile: str, seed: int) -> Scenario:
    populations = {
        "concentrated": (0, 0, 0, 0, 120),
        "distributed": (0, 30, 30, 30, 30),
    }
    floors = tuple(
        Floor(number=i, purpose="Residential" if i else "Lobby", occupants=n)
        for i, n in enumerate(populations[profile])
    )
    return Scenario(
        building=Building(floors=floors, cars=(Elevator(), Elevator())),
        demand=Demand(
            mode="automatic", seed=seed, minutes=45, trips_per_person_hour=0.6
        ),
    )


def compare(profile: str, seed: int) -> list[dict]:
    base = scenario(profile, seed)
    trace = None
    rows = []
    for policy in POLICIES:
        viewer = Viewer(0)
        viewer.configure(0, base.model_copy(update={"parking": Parking(policy=policy)}))
        viewer.advance_to(viewer.horizon + 60 * 60_000)
        # Compare the actual arrivals, including private destinations, only
        # after playback. Planning sees origins as calls occur.
        current = [
            (e.time_ms, e.origin, e.destination, e.count)
            for e, _ in viewer.uncommitted
            if e.kind == "arrival"
        ]
        if trace is not None and current != trace:
            raise RuntimeError("Mismatched traffic")
        trace = current
        if viewer.can_play or viewer.unserved or viewer.served != len(trace):
            raise RuntimeError("Incomplete run or unserved passenger")
        snapshot = viewer.snapshot()
        rows.append(
            {
                "profile": profile,
                "seed": seed,
                "policy": policy,
                **{
                    k: snapshot[k]
                    for k in (
                        "served",
                        "unserved",
                        "mean_ms",
                        "p95_ms",
                        "empty_floors",
                        "parking_moves",
                        "parking_floors",
                    )
                },
            }
        )
    return rows


if __name__ == "__main__":
    print(
        json.dumps(
            [
                r
                for profile in ("concentrated", "distributed")
                for seed in SEEDS
                for r in compare(profile, seed)
            ],
            indent=2,
        )
    )

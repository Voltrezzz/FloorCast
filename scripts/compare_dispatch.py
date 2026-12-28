"""Phase 5 paired synthetic check. Run from the checkout with python -m scripts.compare_dispatch."""

from statistics import mean

from floorcast.config import Building, Demand, Floor, Scenario
from floorcast.demand import generate
from floorcast.simulation import Simulation


def compare(seed: int) -> None:
    building = Building(
        floors=tuple(
            Floor(
                number=i,
                purpose="Residential" if i else "Lobby",
                occupants=32 if i else 0,
            )
            for i in range(7)
        ),
        cars=({"floor_ms": 2000}, {"floor_ms": 1200, "start": 6}),
    )
    arrivals = generate(
        Scenario(
            building=building,
            demand=Demand(
                mode="automatic", seed=seed, minutes=15, trips_per_person_hour=1.5
            ),
        )
    )
    for policy in ("group", "nearest", "directional"):
        sim = Simulation(building=building.model_copy(update={"policy": policy}))
        for trip in arrivals:
            sim.request(
                trip.request_id,
                trip.origin,
                trip.destination,
                at_ms=trip.time_ms,
                count=trip.count,
                source=trip.source,
            )
        trace = sim.advance_until_idle(86_400_000)
        waits = [e.wait_ms for e in trace if e.kind == "boarded"]
        empty = sum(
            abs(e.car.target - e.car.floor)
            for e in trace
            if e.kind == "departed" and not e.car.occupancy
        )
        exits = sum(e.kind == "exited" for e in trace)
        assert len(waits) == exits == len(arrivals) and sim.pending == 0
        print(
            f"{seed:4} {policy:12} {exits:5} {mean(waits) / 1000:8.2f} {max(waits) / 1000:8.2f} {empty:6}"
        )


if __name__ == "__main__":
    print("seed policy       exits   mean_s    max_s  empty")
    for seed in (17, 42, 93):
        compare(seed)

"""Generate the Pages demonstration from real, paused viewer snapshots."""

import json

from floorcast.config import Building, Elevator, Floor, Scenario, Sensors
from floorcast.viewer import Viewer


def frames(*, sensors: Sensors | None = None):
    building = Building(
        name="Residential tower",
        engine="collective",
        cars=(Elevator(capacity=4), Elevator(capacity=4, start=5, floor_ms=1500)),
        floors=tuple(
            Floor(number=i, purpose="Residential" if i else "Lobby") for i in range(6)
        ),
    )
    run = Viewer(0)
    # Manual mode already submits the first trip from lobby to top floor.
    run.configure(0, Scenario(building=building, sensors=sensors or Sensors()))
    for ms in range(0, 60_001, 100):
        run.advance_to(ms)
        if ms == 500:
            run.add(5, 0, 2)
        if ms == 1000:
            run.add(1, 3, 2)
        yield run.snapshot()
        run.uncommitted.clear()
        if not run.can_play:
            assert run.served == 5 and run.unserved == 0
            return
    raise RuntimeError("Replay did not drain")


if __name__ == "__main__":
    print(json.dumps(list(frames()), separators=(",", ":"), allow_nan=False))

from floorcast.config import Building, Floor
from floorcast.simulation import Simulation


def test_explicit_residential_fixture_replays_default_trip():
    default = Simulation()
    configured = Simulation(building=Building())
    for sim in (default, configured):
        sim.request("r", 0, 2)
    assert configured.advance(10_000) == default.advance(10_000)
    assert configured.car.floor == 2


def test_parking_trip_uses_configured_travel_time_and_capacity():
    building = Building(
        floors=(Floor(number=-1, purpose="Parking"), *Building().floors),
        capacity=3,
        floor_ms=1500,
    )
    sim = Simulation(building=building)
    sim.request("party", -1, 2, count=3)
    trace = sim.advance(16_000)
    assert next(event for event in trace if event.kind == "boarded").car.occupancy == 3
    assert [event.time_ms for event in trace if event.kind == "landed"] == [1500, 9000]
    assert sim.pending == 0 and sim.car.floor == 2

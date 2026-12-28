from scripts.pages_replay import Sensors, frames


def test_replay_cabins_follow_physical_motion_with_delayed_observations():
    replay = list(frames())
    delayed = list(frames(sensors=Sensors(enabled=True, delay_ms=700)))
    assert len(replay) == 221
    assert delayed[-1]["time_ms"] == 22_700
    for index, snapshot in enumerate(replay):
        assert snapshot["time_ms"] == index * 100
        floors = snapshot["floors"]
        assert sum(f["waiting"] for f in floors) == snapshot["waiting"]
        assert sum(f["exited"] for f in floors) == snapshot["served"]
        onboard = sum(u["car"]["occupancy"] for u in snapshot["cars"])
        assert sum(f["boarded"] for f in floors) == snapshot["served"] + onboard
        assert snapshot["cars"] == delayed[index]["cars"]
        for unit in snapshot["cars"]:
            car = unit["car"]
            motion = unit["motion"]
            if motion:
                assert motion["start_ms"] <= snapshot["time_ms"] < motion["end_ms"]
                assert abs(car["floor"] - car["target"]) == 1
            else:
                assert car["target"] is None
    up, down = replay[40]["cars"]
    assert up["motion"] == {"start_ms": 3000, "end_ms": 5000}
    assert down["motion"] == {"start_ms": 3500, "end_ms": 5000}
    assert [unit["car"]["occupancy"] for unit in replay[60]["cars"]] == [3, 2]
    assert [unit["car"]["floor"] for unit in replay[-1]["cars"]] == [5, 0]
    assert replay[-1]["served"] == 5

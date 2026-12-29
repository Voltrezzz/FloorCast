from dataclasses import replace
from typing import get_args

import pytest
from fastapi.testclient import TestClient

from floorcast.api import create_app
from floorcast.config import Category, Learning, Scenario
from floorcast.demand import generate
from floorcast.learning import DemandModel
from floorcast.profiles import preset
from floorcast.simulation import Simulation
from floorcast.viewer import Viewer


def test_seeded_hospital_protects_restricted_floor():
    scenario = preset("hospital")
    requests = generate(scenario)
    assert requests == generate(scenario)
    assert all(r.source == "synthetic" for r in requests)
    assert any(r.group == "medical" and r.urgent for r in requests)
    assert any(r.role == "staff" and not r.urgent for r in requests)
    view = Viewer(0)
    view.configure(0, scenario)
    view.advance_to(4_000_000)
    assignments = {
        e.request_id: e.car_id for e, _ in view.uncommitted if e.kind == "assigned"
    }
    assert all(
        assignments[r.request_id] == "E3" for r in requests if r.group == "medical"
    )
    assert {
        e.request_id
        for e, _ in view.uncommitted
        if e.kind == "assigned" and "urgent" in e.reason
    } == {r.request_id for r in requests if r.urgent}
    assert view.unserved == 0 and view.served == sum(r.count for r in requests)


@pytest.mark.parametrize("category", get_args(Category))
def test_preset_roundtrip_access_and_conservation(category):
    s = preset(category)
    assert Scenario.model_validate_json(s.model_dump_json()) == s
    assert s.building.floor_numbers[0] == -1
    assert 0 in s.building.floor_numbers
    population = {f.number: f.occupants for f in s.building.floors}
    restricted = {f.number for f in s.building.floors if f.staff_only}
    trips = generate(s)
    assert trips
    for trip in trips:
        assert trip.origin != trip.destination
        population[trip.origin] -= trip.count
        population[trip.destination] += trip.count
        assert population[trip.origin] >= 0
        if {trip.origin, trip.destination} & restricted:
            assert trip.role == "staff"
    viewer = Viewer(0)
    viewer.configure(0, s)
    viewer.advance_to(4_000_000)
    assert not viewer.can_play and viewer.served == sum(t.count for t in trips)
    assert not viewer.unserved


def test_role_priority_and_clinical_group_are_independent():
    sim = Simulation(building=preset("hospital").building)
    sim.request("visitor", 0, 4, urgent=True)
    sim.request("wrong-group", 0, 4, role="staff", group="passenger", urgent=True)
    sim.request("routine", 0, 4, role="staff", group="medical")
    sim.request("emergency", 0, 4, role="staff", group="medical", urgent=True)
    trace = sim.advance_until_idle(100_000)
    assert [e.request_id for e in trace if e.kind == "unserved"] == [
        "visitor",
        "wrong-group",
    ]
    assert [(e.request_id, e.car_id) for e in trace if e.kind == "assigned"] == [
        ("emergency", "E3"),
        ("routine", "E3"),
    ]
    assert not sim.pending


def with_demand(s, **changes):
    data = s.model_dump()
    data["demand"].update(changes)
    return Scenario.model_validate(data)


def test_priority_and_fleet_edits_leave_traffic_exogenous():
    s = preset("hospital")
    plain = generate(with_demand(s, urgent_share=0))
    urgent = generate(with_demand(s, urgent_share=1))
    assert plain != urgent
    assert tuple(replace(t, urgent=False) for t in urgent) == plain
    data = s.model_dump(mode="json")
    data["building"]["cars"][2]["available"] = False
    offline = Scenario.model_validate(data)
    assert generate(offline) == generate(s)
    v = Viewer(0)
    v.configure(0, offline)
    v.advance_to(4_000_000)
    assert v.unserved == sum(t.group == "medical" for t in plain)
    assert v.forecast.snapshot()["observed_calls"] == len(plain)


def test_weekend_mall_closed_hour_and_hourly_boundary():
    s = preset("mall")
    assert not generate(with_demand(s, starts_at="2026-01-10T09:00", minutes=60))
    crossing = generate(with_demand(s, starts_at="2026-01-10T09:30", minutes=60))
    assert crossing and min(r.time_ms for r in crossing) >= 1_800_000
    assert len(generate(s)) > len(
        generate(with_demand(s, starts_at="2026-01-05T14:00"))
    )


def test_office_profiles_and_priors_use_local_calendar():
    office = preset("office")
    am = generate(office)
    lunch = generate(with_demand(office, starts_at="2026-01-05T12:00"))
    assert sum(t.origin == 0 for t in am) / len(am) > sum(
        t.origin == 0 for t in lunch
    ) / len(lunch)
    assert sum(t.destination == 1 for t in lunch) / len(lunch) > sum(
        t.destination == 1 for t in am
    ) / len(am)
    m = DemandModel(
        office.building.floors, Learning(cold_start="prior"), category="office"
    )
    at = office.demand.start()
    assert (
        m.predict(at).floors[1].probability
        > m.predict(at.replace(hour=12)).floors[1].probability
    )
    assert m.exposure == m.calls == 0


def test_custom_windows_and_invalid_overlaps():
    s = preset("custom")
    period = {"days": "weekdays", "start_hour": 8, "end_hour": 9, "multiplier": 0}
    assert not generate(with_demand(s, periods=[period]))
    with pytest.raises(ValueError, match="overlap"):
        with_demand(s, periods=[period, {**period, "days": "daily"}])
    with pytest.raises(ValueError, match="end after"):
        with_demand(s, periods=[{**period, "end_hour": 8}])
    with pytest.raises(ValueError):
        with_demand(s, medical_share=1.1)
    assert generate(
        with_demand(s, periods=[{**period, "days": "weekends"}])
    ) == generate(s)


def test_editor_api_and_checkpoint_retain_edited_profile(tmp_path):
    path = tmp_path / "profile.sqlite"
    clock = [0]
    with TestClient(create_app(lambda: clock[0], database=path)) as client:
        original = client.get("/api/view").json()
        assert original["scenario"]["building"]["category"] == "residential"
        assert client.get("/api/presets/unknown").status_code == 422
        s = client.get("/api/presets/hospital").json()
        assert client.get("/api/view").json() == original
        s["building"]["name"] = "Test hospital"
        s["demand"]["periods"][0]["multiplier"] = 1.1
        client.put(
            "/api/config", json={"revision": original["revision"], "scenario": s}
        ).raise_for_status()
        key = client.cookies.get("floorcast")
        client.post("/api/control", json={"action": "play"}).raise_for_status()
        clock[0] = 785_000
        before = client.post("/api/control", json={"action": "pause"}).json()
        assert before["served"] > 0 and before["scenario"] == s
    with TestClient(create_app(lambda: clock[0], database=path)) as client:
        client.cookies.set("floorcast", key)
        assert client.get("/api/view").json() == before


@pytest.mark.parametrize("category", get_args(Category))
def test_edited_preset_replays_across_modes_and_policies(category):
    data = preset(category).model_dump(mode="json")
    data["building"]["floors"][0].update(occupants=17, purpose="Bike parking")
    data["building"]["cars"][0].update(floor_ms=1750, capacity=9)
    data["demand"].update(
        seed=73,
        trips_per_person_hour=0.125,
        periods=[{"start_hour": 0, "end_hour": 24, "multiplier": 1.075}],
    )
    scenario = Scenario.model_validate(data)
    restored = Scenario.model_validate_json(scenario.model_dump_json())
    assert restored == scenario
    expected = generate(scenario)
    assert expected
    for policy in ("group", "nearest", "directional", "fcfs"):
        building = restored.building.model_copy(update={"policy": policy})
        assert generate(restored.model_copy(update={"building": building})) == expected

    viewer = Viewer(0)
    for mode in ("automatic", "hybrid", "manual"):
        configured = with_demand(restored, mode=mode)
        viewer.configure(0, configured)
        if mode == "automatic":
            with pytest.raises(ValueError, match="manual or hybrid"):
                viewer.add(0, 1)
        else:
            viewer.add(0, 1)
        viewer.advance_to(4_000_000)
        arrivals = [e for e, _ in viewer.uncommitted if e.kind == "arrival"]
        synthetic = [
            (e.request_id, e.time_ms, e.origin, e.destination, e.count)
            for e in arrivals
            if e.source == "synthetic"
        ]
        assert synthetic == (
            []
            if mode == "manual"
            else [
                (r.request_id, r.time_ms, r.origin, r.destination, r.count)
                for r in expected
            ]
        )
        # Manual mode includes the initial fixture trip.
        assert (
            sum(e.source == "manual" for e in arrivals)
            == {"manual": 2, "hybrid": 1, "automatic": 0}[mode]
        )
        assert not viewer.can_play


def test_export_validation_checks_hidden_fields_and_windows_without_starting_run():
    with TestClient(create_app()) as client:
        before = client.get("/api/view").json()
        scenario = client.get("/api/presets/office").json()
        url = "/api/config/validate"
        assert client.post(url, json=scenario).json() == scenario
        demand = scenario["demand"]
        demand.update(mode="manual", max_party=1.5)
        assert client.post(url, json=scenario).status_code == 422
        demand["max_party"] = 1
        demand["periods"].append(demand["periods"][0])
        assert client.post(url, json=scenario).status_code == 422
        assert client.get("/api/view").json() == before


def test_edited_residential_access_is_enforced_for_existing_demand():
    data = preset("residential").model_dump(mode="json")
    restricted = data["building"]["floors"][-1]
    restricted["staff_only"] = True
    scenario = Scenario.model_validate(data)
    trips = generate(scenario)
    denied = {
        r.request_id
        for r in trips
        if restricted["number"] in (r.origin, r.destination) and r.role != "staff"
    }
    assert denied
    viewer = Viewer(0)
    viewer.configure(0, scenario)
    viewer.advance_to(4_000_000)
    assert {
        e.request_id for e, _ in viewer.uncommitted if e.kind == "unserved"
    } == denied
    assert not any(
        e.request_id in denied and e.kind in ("assigned", "boarded")
        for e, _ in viewer.uncommitted
    )
    assert viewer.served == sum(r.count for r in trips if r.request_id not in denied)

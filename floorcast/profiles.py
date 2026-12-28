"""Editable synthetic starting points. All assumptions travel with the scenario."""

from .config import (
    Building,
    Category,
    Demand,
    Elevator,
    Floor,
    Parking,
    Scenario,
    TrafficPeriod,
)


def preset(category: Category) -> Scenario:
    public = Elevator(capacity=10, roles=("passenger",))
    service = Elevator(capacity=8, group="service", rated_kg=1200)
    cars = (public, service)
    parking = Parking()
    start = "2026-01-05T08:00"
    restricted = ()
    off_peak = 0.25
    medical = urgency = 0.0
    periods = ()
    if category == "residential":
        name = "Residential apartments"
        levels = [("Parking", 12), ("Lobby", 8)] + [("Residential", 30)] * 5
        parking = Parking(policy="adaptive")
    elif category == "hospital":
        name = "General hospital"
        levels = [
            ("Parking", 20),
            ("Emergency department", 40),
            ("Reception", 60),
            ("Diagnostics", 36),
            ("Hospital ward", 80),
            ("Operating theatre", 24),
        ]
        restricted = (4,)
        cars = (
            public,
            Elevator(group="staff", roles=("staff",), capacity=8, start=2),
            Elevator(
                group="medical",
                roles=("staff",),
                capacity=12,
                rated_kg=1800,
                floor_ms=1300,
            ),
        )
        off_peak = 0.85
        medical, urgency = 0.2, 0.35
        periods = (
            TrafficPeriod(
                start_hour=6,
                end_hour=9,
                multiplier=1.6,
                origin="Parking",
                destination="Hospital ward",
            ),
            TrafficPeriod(
                start_hour=14,
                end_hour=17,
                multiplier=1.8,
                origin="Reception",
                destination="Hospital ward",
            ),
            TrafficPeriod(
                start_hour=18, end_hour=21, multiplier=1.4, destination="Parking"
            ),
        )
    elif category == "office":
        name = "Office tower"
        levels = [
            ("Parking", 50),
            ("Reception", 120),
            ("Canteen", 10),
            ("Conference hall", 10),
        ] + [("Workspace", 32)] * 5
        cars = (
            public,
            service,
            Elevator(
                capacity=14,
                rated_kg=1300,
                group="express",
                floors=(-1, 0, 5, 6, 7),
                floor_ms=1000,
            ),
        )
        parking = Parking(policy="adaptive", idle_seconds=90)
        periods = (
            TrafficPeriod(
                days="weekdays",
                start_hour=7,
                end_hour=10,
                multiplier=2,
                origin="Reception",
                destination="Workspace",
                preference=12,
            ),
            TrafficPeriod(
                days="weekdays",
                start_hour=10,
                end_hour=12,
                multiplier=0.8,
                destination="Conference hall",
            ),
            TrafficPeriod(
                days="weekdays",
                start_hour=12,
                end_hour=14,
                multiplier=1.5,
                destination="Canteen",
                preference=40,
            ),
            TrafficPeriod(
                days="weekdays",
                start_hour=14,
                end_hour=17,
                multiplier=0.8,
                destination="Workspace",
            ),
            TrafficPeriod(
                days="weekdays",
                start_hour=17,
                end_hour=20,
                multiplier=2,
                origin="Workspace",
                destination="Reception",
            ),
        )
    elif category == "mall":
        name = "Shopping centre"
        levels = [
            ("Parking", 70),
            ("Lobby", 80),
            ("Retail", 75),
            ("Retail", 60),
            ("Cafeteria", 45),
            ("Cinema", 40),
        ]
        start = "2026-01-10T14:00"
        cars = (
            Elevator(capacity=16, rated_kg=1500),
            Elevator(capacity=16, rated_kg=1500, start=2),
            service,
        )
        off_peak = 0
        periods = (
            TrafficPeriod(
                days="weekdays",
                start_hour=10,
                end_hour=21,
                multiplier=1,
                destination="Retail",
                preference=2,
            ),
            TrafficPeriod(
                days="weekends",
                start_hour=10,
                end_hour=21,
                multiplier=1.8,
                destination="Retail",
                preference=2,
            ),
            TrafficPeriod(
                start_hour=21, end_hour=23, multiplier=0.5, destination="Parking"
            ),
        )
    elif category == "hotel":
        name = "City hotel"
        levels = [("Parking", 12), ("Reception", 45), ("Cafeteria", 18), ("Gym", 8)] + [
            ("Hotel rooms", 36)
        ] * 3
        periods = (
            TrafficPeriod(
                start_hour=7,
                end_hour=10,
                multiplier=1.5,
                origin="Hotel rooms",
                destination="Cafeteria",
            ),
            TrafficPeriod(
                start_hour=14,
                end_hour=19,
                multiplier=1.4,
                origin="Reception",
                destination="Hotel rooms",
            ),
        )
    elif category == "education":
        name = "Teaching centre"
        levels = [
            ("Parking", 15),
            ("Reception", 80),
            ("Canteen", 20),
            ("Classroom", 55),
            ("Classroom", 55),
            ("Staff-only floor", 15),
        ]
        restricted = (4,)
        cars = (public, Elevator(group="staff", roles=("staff",), capacity=8))
        periods = (
            TrafficPeriod(
                days="weekdays",
                start_hour=8,
                end_hour=12,
                multiplier=1.7,
                destination="Classroom",
            ),
            TrafficPeriod(
                days="weekdays",
                start_hour=12,
                end_hour=14,
                multiplier=1.5,
                destination="Canteen",
                preference=16,
            ),
            TrafficPeriod(
                days="weekdays",
                start_hour=14,
                end_hour=18,
                multiplier=1.1,
                destination="Reception",
            ),
        )
    elif category == "custom":
        name = "Custom building"
        levels = [("Parking", 10), ("Lobby", 30), ("Custom", 40)]
        off_peak = 1
        cars = (Elevator(capacity=8),)
    else:
        raise ValueError("Unknown building category")
    floors = tuple(
        Floor(number=i, purpose=purpose, occupants=n, staff_only=i in restricted)
        for i, (purpose, n) in enumerate(levels, -1)
    )
    return Scenario(
        building=Building(name=name, category=category, floors=floors, cars=cars),
        demand=Demand(
            mode="hybrid",
            minutes=30,
            starts_at=start,
            max_party=3,
            trips_per_person_hour=0.6,
            periods=periods,
            off_peak=off_peak,
            staff_share={"hospital": 0.3, "education": 0.1}.get(category, 0),
            medical_share=medical,
            urgent_share=urgency,
        ),
        parking=parking,
    )

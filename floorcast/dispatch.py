"""Pure dispatch over visible calls and idle, eligible car identifiers."""

from dataclasses import dataclass

from .config import Policy
from .domain import HallCall

# Synthetic fairness threshold. Once promoted, a call ties urgent traffic by age.
AGING_MS = 60_000


@dataclass(frozen=True)
class Ticket:
    call: HallCall
    eligible: frozenset[str]
    urgent: bool


@dataclass(frozen=True)
class IdleCar:
    id: str
    floor: int
    floor_ms: int
    heading: int
    trips: int

    def distance(self, ticket: Ticket) -> int:
        return abs(self.floor - ticket.call.origin)


@dataclass(frozen=True)
class Assignment:
    ticket: Ticket
    car: IdleCar
    reason: str


def _match(
    tickets: list[Ticket], cars: tuple[IdleCar, ...]
) -> list[tuple[Ticket, IdleCar]]:
    """Retain all feasible car subsets for the priority-ordered accepted calls."""
    # Each subset needs only its cheapest permutation. Later calls can only
    # distinguish these permutations by which cars are still free.
    plans: dict[frozenset[str], tuple[int, int, tuple[str, ...]]] = {
        frozenset(): (0, 0, ())
    }
    accepted = []
    for ticket in tickets:
        expanded = {}
        for used, (travel, trips, ids) in plans.items():
            for car in cars:
                if car.id in used or car.id not in ticket.eligible:
                    continue
                mask = used | {car.id}
                cost = (
                    travel + car.distance(ticket) * car.floor_ms,
                    trips + car.trips,
                    (*ids, car.id),
                )
                if mask not in expanded or cost < expanded[mask]:
                    expanded[mask] = cost
        if expanded:
            plans = expanded
            accepted.append(ticket)
            if len(accepted) == len(cars):
                break
    by_id = {c.id: c for c in cars}
    return [
        (ticket, by_id[key])
        for ticket, key in zip(accepted, min(plans.values())[2], strict=True)
    ]


def _sweep(car: IdleCar, ticket: Ticket) -> tuple[int, int, int]:
    """LOOK-inspired pickup sweep, reversing when no matching call is ahead."""
    call = ticket.call
    ahead = (call.origin - car.floor) * car.heading
    aligned = (call.direction == "up") == (car.heading == 1)
    if ahead >= 0 and aligned:
        return (0, abs(ahead), call.seq)
    if ahead > 0:
        return (1, -ahead, call.seq)  # turn at the furthest opposite call
    if not aligned:
        return (2, abs(ahead), call.seq)
    return (3, -abs(ahead), call.seq)


def dispatch(
    policy: Policy,
    now: int,
    waiting: tuple[Ticket, ...],
    cars: tuple[IdleCar, ...],
    queues: dict[int, int] | None = None,
) -> list[Assignment]:
    def promoted(ticket: Ticket) -> bool:
        return now - ticket.call.time_ms >= AGING_MS

    def priority(ticket: Ticket) -> int:
        return 0 if ticket.urgent or promoted(ticket) else 1

    # Break simultaneous ordinary ties only when every queue was observed.
    def order(t: Ticket) -> tuple[int, int, int, int]:
        queue = queues[t.call.origin] if queues and priority(t) else 0
        return priority(t), t.call.time_ms, -queue, t.call.seq

    tickets = (
        sorted(waiting, key=lambda t: t.call.seq)
        if policy == "fcfs"
        else sorted(waiting, key=order)
    )
    pairs = []
    if policy == "group":
        pairs = _match(tickets, cars)
    elif policy in ("nearest", "fcfs"):
        free = list(cars)
        for ticket in tickets:
            options = [c for c in free if c.id in ticket.eligible]
            if options:
                chosen = min(
                    options,
                    key=lambda c: (
                        c.distance(ticket) if policy == "nearest" else 0,
                        c.id,
                    ),
                )
                free.remove(chosen)
                pairs.append((ticket, chosen))
                if not free:
                    break
    else:
        for car in cars:
            candidates = [t for t in tickets if car.id in t.eligible]
            if not candidates:
                continue
            # An aged call overrides the sweep to bound overtaking.
            first = candidates[0]
            chosen = (
                first
                if promoted(first)
                else min(candidates, key=lambda t: (priority(t), _sweep(car, t)))
            )
            tickets.remove(chosen)
            pairs.append((chosen, car))

    criterion = {
        "group": "joint travel",
        "nearest": "nearest",
        "directional": "sweep",
        "fcfs": "FIFO",
    }[policy]
    result = []
    for ticket, car in pairs:
        rank = "aged" if promoted(ticket) else "urgent" if ticket.urgent else "normal"
        distance = car.distance(ticket)
        reason = f"{criterion} · {rank} · L{ticket.call.origin} · {distance} fl / {distance * car.floor_ms / 1000:g} s"
        if queues and rank == "normal":
            reason += f" · estimated queue {queues[ticket.call.origin]}"
        result.append(Assignment(ticket, car, reason))
    return result


def degraded_dispatch(
    now: int, waiting: tuple[Ticket, ...], available: tuple[str, ...]
) -> list[tuple[str, HallCall]]:
    """Keep serving eligible calls without consulting stale positions."""
    free = list(available)
    assignments = []
    for ticket in sorted(
        waiting,
        key=lambda t: (not (t.urgent or now - t.call.time_ms >= AGING_MS), t.call.seq),
    ):
        key = next((key for key in free if key in ticket.eligible), None)
        if key:
            free.remove(key)
            assignments.append((key, ticket.call))
        if not free:
            break
    return assignments

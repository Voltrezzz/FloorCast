# Target architecture

A Python modular monolith owns each run. One serialized writer per run advances SimPy. Isolate its queue behind a clock adapter so tests can advance to exact virtual instants. Keep configuration and model versions fixed for a replay. A change creates a versioned input event. No browser timer drives physics.

| Boundary | Proposed typed operation | Responsibility |
|---|---|---|
| Configuration | validate(raw) → BuildingVersion | Floors, purposes, groups, constraints and travel parameters |
| Independent demand | generate(profile, seed, horizon) → iterable of Arrival | Private arrivals and destinations. Manual commands join at effective time |
| Clock and simulation | advance(until_ms) → ordered DomainEvents | Validate commands, evolve cars and riders, emit transitions and snapshot |
| Sensors | observe(current_event, sensor_state, rng) → Measurements | Only current authorized signals with confidence and missingness |
| Fusion | estimate(measurements, previous) → Observation | Estimate queues, occupancy and health without truth access |
| Predictor | update(observed_bucket) → ModelVersion; predict(context) → Forecast | Past available data and exposure only |
| Dispatch | assign(observation, eligible_cars) → Assignment or Deferred | Explain policy and reject stale commands on application |
| Optimization | park(idle_cars, forecast, constraints) → ParkingPlan | Coordinate idle targets under service precedence |
| Maintenance | transition(car, command_or_fault) → AvailabilityEvent | Block new service and manage safe recovery |
| Storage | append(run, expected_seq, batch) → cursor | Persist versioned events transactionally and detect competing writes |
| API and rendering | snapshot(run) → View; subscribe(after_seq) → ViewEvents | FastAPI REST commands, filtered WebSocket updates and read-only browser projections |
| Experiments | run(manifest, policy) → metrics | Headless replications and offline truth-based scoring |

Phase 1 may project a conventional hall call directly from an arrival. Expose cabin selections only after boarding. Keep generated demand, private queues, raw storage handles and evaluation truth out of policy objects. At runtime validate eligibility again against authoritative state. A full or inaccessible car must defer safely.

## State and ordering

A closed idle car can begin travel or open at its current landing. Travelling has one direction and a target. Only arrival at a landing permits opening. Opening → open → closing → closed. During open, exit before boarding. On closure choose travel or idle. Occupancy equals boarded minus exited, remains within passenger and load bounds and changes only at an open landing. A request moves waiting → assigned → onboard → completed. Only unboarded assignments may return to waiting on withdrawal. Unavailable cars cannot accept or transport passengers. Mid-trip fault handling needs a separate safe-stop specification before Phase 8.

Order by virtual millisecond, then deterministic stages (availability, completed physical transitions, new calls, service decisions, speculative timers), then insertion order. Process consequences causally, with no scheduling into the past. Invalidate stale timeouts by generation on assignment. A call at the expiry instant wins. Reject conflicting commands before mutation. Test same-time transitions explicitly because SimPy insertion order alone cannot encode these priorities.

The browser interpolates between authorized motion endpoints using virtual time and freezes on pause. Reconnect using a snapshot and cursor on gaps. Keep camera state local. Later visualization uses React, TypeScript, Vite, React Three Fiber and a restrained architectural blueprint style. Add charting, numerical and incremental learning dependencies only with the features that use them.

## Phase 1 interface

Use one floorcast.simulation.Simulation per run on a single thread. The immutable records in floorcast/domain.py define the synthetic fixture. Simulation(available=False) rejects requests. Availability is fixed for this phase.

- request(request_id, origin, destination, count=1, at_ms=None) schedules a party at the current or a future millisecond. IDs are unique per run and use 1–128 ASCII letters, digits, underscores or hyphens. Invalid inputs raise ValueError before acceptance. A new call submitted after advancing to an instant is processed on the next advance, after work already completed there.
- advance(until_ms) returns a tuple of new internal events through the inclusive absolute horizon. Each SimPy timeout queues work for its stage. Physical completions precede calls, then zero-delay service callbacks execute. Equal-stage arrivals retain submission order. Positive travel and door durations prevent zero-time cycling. An empty queue still advances to the horizon.
- play(elapsed_ms, speed=1) advances relatively by elapsed milliseconds times a positive integer. pause() freezes advancement and resume() continues. reset() clears all input, output and pending callbacks. Re-submit identical commands for replay. Manual input is deterministic without an RNG.
- car exposes the latest immutable state. pending counts all unfinished submissions through final closure, including future inputs. Keep pending and the private trace away from dispatch. calls exposes only hall calls whose arrival times have been reached. FCFS receives a visible call and an eligibility flag. It cannot inspect the simulation. The engine uses the destination to derive direction and routes to the cabin selection only after boarding.

The car serves one accepted rider to completion before taking another. Each stop runs a full door cycle, even for a waiting pickup on the final landing. Storage of request IDs and hall calls grows with the number of requests. Consume event batches incrementally for longer runs. Persistence, calendar profiles and real-time display are outside this fixture.

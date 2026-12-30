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

A closed idle car can begin travel or open at its current landing. Travelling has one direction and a target. Only arrival at a landing permits opening. Opening → open → closing → closed. During open, exit before boarding. On closure choose travel or idle. Occupancy equals boarded minus exited, remains within passenger and load bounds and changes only at an open landing. A request moves waiting → assigned → onboard → completed. Only unboarded assignments may return to waiting on withdrawal. Unavailable cars cannot accept or transport passengers. Phase 8 models controlled withdrawal of a car whose committed movement and doors remain operable. See the withdrawal rules below.

Order by virtual millisecond, then deterministic stages (availability, completed physical transitions, new calls, service decisions, speculative timers), then insertion order. Process consequences causally, with no scheduling into the past. Invalidate stale timeouts by generation on assignment. A call at the expiry instant wins. Reject conflicting commands before mutation. Test same-time transitions explicitly because SimPy insertion order alone cannot encode these priorities.

The browser interpolates between authorized motion endpoints using virtual time and freezes on pause. Reconnect using a snapshot and cursor on gaps. Keep camera state local. Later visualization uses React, TypeScript, Vite, React Three Fiber and a restrained architectural blueprint style. Add charting, numerical and incremental learning dependencies only with the features that use them.

## Phase 1 interface

Use one floorcast.simulation.Simulation per run on a single thread. The immutable records in floorcast/domain.py define the synthetic fixture. Simulation(available=False) rejects requests. Availability is fixed for this phase.

- request(request_id, origin, destination, count=1, at_ms=None) schedules a party at the current or a future millisecond. IDs are unique per run and use 1–128 ASCII letters, digits, underscores or hyphens. Invalid inputs raise ValueError before acceptance. A new call submitted after advancing to an instant is processed on the next advance, after work already completed there.
- advance(until_ms) returns a tuple of new internal events through the inclusive absolute horizon. Each SimPy timeout queues work for its stage. Physical completions precede calls, then zero-delay service callbacks execute. Equal-stage arrivals retain submission order. Positive travel and door durations prevent zero-time cycling. An empty queue still advances to the horizon.
- play(elapsed_ms, speed=1) advances relatively by elapsed milliseconds times a positive integer. pause() freezes advancement and resume() continues. reset() clears all input, output and pending callbacks. Re-submit identical commands for replay. Manual input is deterministic without an RNG.
- car exposes the latest immutable state. pending counts all unfinished submissions through final closure, including future inputs. Keep pending and the private trace away from dispatch. calls exposes only hall calls whose arrival times have been reached. FCFS receives a visible call and an eligibility flag. It cannot inspect the simulation. The engine uses the destination to derive direction and routes to the cabin selection only after boarding.

The car serves one accepted rider to completion before taking another. Each stop runs a full door cycle, even for a waiting pickup on the final landing. Storage of request IDs and hall calls grows with the number of requests. Consume event batches incrementally for longer runs. Persistence, calendar profiles and real-time display are outside this fixture.

## Phase 2 viewer

The FastAPI lifespan task advances active runs on a 50 ms cadence using elapsed monotonic time. Each session has a SimPy environment. The event loop serializes synchronous advancement and commands in one worker. End-of-run advancement stops at the last door closure even if a high-speed tick would overshoot. Browser frame rate and socket delivery cannot slow the virtual clock. The existing headless advance(until_ms) retains its original horizon behavior.

GET /api/view creates or resumes a session, sets an opaque HttpOnly SameSite cookie and returns a full snapshot. POST /api/control accepts a JSON action of play, pause, reset, speed (integer speed) or request (integer origin and destination). Use a valid session and same-origin requests. The server rejects unsupported speeds and invalid passenger inputs. Commands affect only the session run. A failed network response leaves delivery uncertain, so the UI reconnects for state and avoids automatically retrying mutations.

WebSocket /api/live starts with a full view and sends updates when the cursor changes. The browser accepts newer cursors within the current connection generation. A missing intermediate snapshot is safe because each update includes current state and the latest 32 public log entries. Reconnect fetches another full snapshot. Multiple clients can share the same browser session. Limit 100 concurrent in-memory runs and 1000 requests per run for this development server. A session expires after 30 minutes without a socket or request. No cross-device run persistence yet.

The orthographic model maps ordered fixture floors to slabs, staircases, two apartment wings, shaft guides and a single cabin. Floor spacing and structural details are illustrative. The camera uses local orbit controls. World positions project to horizontal HTML labels. The cabin uses the authorized departure and landing times. Within a segment the renderer advances at most 100 ms of wall time beyond a snapshot and clamps to the endpoints. Pause and reduced motion use the exact received position. The lightweight elevation uses the same position function directly at each snapshot. WebGL2 support is checked before loading Three.js. A lost active context triggers the fallback.

## Phase 3 scenario lifecycle

floorcast/config.py validates the immutable configuration. floorcast/demand.py prepares automatic arrivals from the seed and scenario before any policy sees them. Simulation enqueues each private arrival at its intended time and projects a hall call when it occurs. The policy receives the same closed observation contract as before, regardless of mode. A policy factory supports deterministic test comparisons.

PUT /api/config takes the current session revision and the complete scenario. A valid edit replaces the run atomically. Reset preserves both configuration and revision and reuses the same synthetic arrivals. The viewer publishes the new building, current run time, public counts and ordered events. Both renderers read floor count and identity from the snapshot. The 3D floor spacing and ground plane use the configured height and ground level. Trips can start or end at basement floors.

In automatic and hybrid modes the clock advances through the configured demand window even while the queue is empty. After the window the simulator drains pending trips and stops at the final closure. Mileage and wait statistics count completed movements and boarded passengers respectively. A group contributes one wait sample per passenger.

## Phase 4 archive and recovery

The API keeps active simulation state in memory and writes each run to SQLite through floorcast/storage.py. A transaction commits queued manual inputs, ordered events and the checkpoint cursor together. The ticker saves event batches as they occur and saves progress at virtual-second intervals when no new events are due. Explicit commands save immediately. The latest instant survives a backend restart to the last successful checkpoint. A failed write evicts the active copy. The next request replays from the persisted checkpoint.

The archive keys each scenario revision and run to a hash of the browser session cookie. On startup restore is lazy. It rebuilds seeded demand and applies logged manual inputs in acceptance order, checks exact event agreement, and resumes paused so downtime never advances virtual time. Clearing the browser cookie starts a separate archive. The single-worker development server assumes exclusive access to live runs. Durable hosted storage and authenticated cross-device access remain deployment work.

The archive stores internal event payloads for replay and separate public projections for viewing and export. Hall-call candidates still reach dispatch through the existing observed-call queue. Imported observations have their own normalized tables. Use a single SQLite file to query runs, versions and imported data while preserving provenance and access boundaries.

## Phase 5 fleet dispatch

One Simulation owns the clock, the request ledger and one independent state machine per car. An empty building.cars list preserves the original E1 fixture and FCFS hook. For a configured fleet, arrivals generate the same opaque hall calls. The engine enforces pickup and drop-off rights, allowed rider roles, service group when specified, passenger capacity, rated mass and fixed availability. The dispatcher receives only the visible hall call, eligible ID set, urgency flag and idle-car summaries. An eligibility set may narrow the possible trips. Policies have no access to the passenger record, a destination field, exact party size, load, future queue, sensor truth or storage.

A car is busy until final door closure. A compatible busy car keeps a call waiting. If all cars are permanently incompatible, the engine records one unserved call at arrival and removes it from pending work. It retains the demand event. Phase 8 recomputes eligibility at availability changes and records incompatible queued calls as unserved.

Simultaneous physical completions and calls precede service callbacks, then a single dispatch pass observes all released cars. Commands accepted after that pass can only affect remaining work. The engine checks eligibility and ownership again on assignment and validates the landing and constraints before boarding. The next target comes from the cabin selection after boarding. In the legacy engine each unit carries one intact party per trip. For collective boarding, see Shared-car service below. Assignment is non-preemptive and waiting calls are reconsidered at the next arrival or release.

See floorcast/dispatch.py for pure ranking, floorcast/simulation.py for application, and tests/test_dispatch.py for simultaneous releases, access, aging and a small exhaustive matching oracle. Both renderers use per-car motion intervals from the server. The viewer aggregates waits per passenger and counts unserved calls separately.

## Phase 6 predictor

The viewer supplies a fresh LiveForecast factory per simulation. Since Phase 7, Simulation forwards observed hall-call times and origins to LiveForecast.call synchronously and reports party size only at boarding. This lets a timer inside a long playback step use earlier observations during that same step. The predictor receives floor definitions, learning settings, a building-local start time and any expressly selected history. It has no simulator, raw event, private passenger record, RNG, seed, demand intensity or storage handle. The same adapter handles manual and synthetic calls.

`floorcast/forecast.py` advances a one-minute observation window using virtual time, including quiet minutes. The simulator caps coverage at the viewer's demand horizon. A call exactly on a minute boundary belongs to the new interval. Before closing an interval, the adapter scores the prediction based on the previous model state. It then updates `floorcast/learning.py` with the observed counts. The dashboard's next-origin distribution can additionally use calls already observed in the open minute. Those partial counts never enter the corresponding score. Running the clock in one large step or several small steps produces the same results.

Manual calls have observable origins but no declared monitoring interval. Their origins accumulate at the start context. Hybrid calls accepted after the demand window contribute origins at the final context without adding exposure. Boarding measurements can still arrive while the fleet drains. Direct model updates accept a missing minute as None. A gap breaks the consecutive evidence window. A future sensor adapter must provide coverage explicitly.

Active service uses the Phase 5 policies. A cold, prior-only, sparse or drifting model raises the fallback flag. The dashboard exposes readiness, uncertainty, sample sizes and out-of-sample errors as diagnostics. Only a ready forecast can inform predictive parking.

## Phase 7 parking and service precedence

The single simulation writer owns each unit's Standby record. It starts observation for available empty idle cars at reset and after final closure. Assignment increments a generation number, clears the deadline and releases any reservation. A callback checks its captured generation and current eligibility. Old callbacks can remain on the SimPy queue without triggering moves. An idle car remains dispatchable throughout observation.

The clock drains all events at the current instant into a stable priority queue. It checks the queue again after every callback, including zero-delay consequences. Physical transitions, hall calls, service and dispatch therefore precede parking. This matters when the call itself enqueues the dispatch. A command accepted after a completed tick cannot rewind an already committed departure.

Simulation supplies parking.py with permitted stops, projected positions, travel times, group, a forecast snapshot and aggregate counts or time gaps from past calls. It withholds the future queue, private destinations and trip records. The planner computes a delay at idle entry and rescores destinations with fresh observations at expiry. A predictive hold is reconsidered at the next minute boundary during monitored demand. Manual trips get a finite check. There are no new plans at or after the monitoring horizon. Already committed travel can finish. Passenger pending counts exclude all parking work.

An accepted plan reserves its destination immediately. Concurrent decisions run in stable insertion order, so later cars account for earlier reservations in their group. Empty travel uses the same physical transition and timing rules as service. The engine keeps doors closed, updates heading and reopens dispatch at each permitted landing before continuing. A staff-only landing requires a dedicated staff car for parking. A skipped stop offers no opportunity to change direction. Ranking reuses the forecast across groups because group-specific evidence is still pending.

The viewer uses the same motion endpoints for passenger and parking travel in both renderers. It reports parked distance as a subset of empty travel. Replay rebuilds reservations, cooldowns and deadlines from the immutable scenario, ordered inputs and virtual time. Even a zero-delay decision settles before the first checkpoint. See tests/test_parking.py and tests/test_parking_api.py.

## Phase 8 maintenance and diagnostics

Each unit tracks maintenance intent separately from cabin state. An in-service car can have a scheduled order and still take calls before it starts. At the effective instant, the availability stage runs before physical completions, new calls, service and parking. The writer marks the unit as withdrawing, clears parking intent and recomputes queued eligibility before dispatch. If a compatible car is currently busy, the eligible call stays queued. A call with no eligible car becomes unserved immediately. Its original arrival remains observable.

Before boarding, withdrawal releases pickup ownership and retains the original call ID, arrival and priority. A second car can claim the call while the first completes its committed empty segment or closes its doors. The old car's callbacks are prevented from boarding the released party. After boarding, the withdrawing car finishes the trip to the assigned destination. It goes offline only after the empty cabin returns to a closed, stationary state. A parked car in motion finishes its current segment to the next permitted landing. A scheduled end or explicit restoration never conjures a new physical state. If an end passes during drain, restore immediately after the safe closure. Call time and past wait remain intact on reassignment.

The diagnostic adapter in floorcast/maintenance.py classifies injected observations using configuration and explicit time thresholds. An anomaly records a suspected fault. A normal sample clears that signal. Operator confirmation withdraws the car and requires alerts to clear before explicit restoration. The simulation models a service withdrawal under a fault alert. It assumes the cabin can finish committed work. A physical actuator failure requiring emergency rescue is outside the model.

The hall-call feed has an independent coverage control. A feed outage excludes the intersected minute bins from rate estimation, scoring and readiness while preserving simulation arrival and service events. Cabin diagnostic values never train the demand model. The forecast recovers readiness from subsequent covered evidence. See THEORY.md for interval conventions. The viewer has one maintenance panel and a scoped operational history. Archive v4 replays controls in command acceptance order relative to passenger inputs before verifying events and demand model state.

## Phase 9 sensor path

The optional SensorSuite samples initialization, physical state transitions, hall queue changes and passenger transfers. The measurement boundary can see physical events and the true waiting ledger. Instruments generate anonymous counter, depth, lobby, load and telemetry readings using independent seeded streams. The virtual clock delivers a packet after the configured latency and drains outstanding packets at the end of playback. Each car has its own Fusion instance. Its inputs are Reading, sensor settings and capacity. No passenger identity, destination or actual occupancy is passed to the filter.

The safety layer keeps authoritative service eligibility, physical motion and capacity checks. Sensor-enabled group dispatch breaks simultaneous ordinary-call ties by estimated queue if every relevant floor has a sufficiently reliable observation at least as recent as its waiting call. Aging, urgency and earlier arrivals retain priority. Missing or outdated telemetry for an idle candidate triggers priority-ordered matching by eligible car ID. Single-car FCFS needs no position ranking. Speculative parking waits for current telemetry and can terminate at an intermediate landing when the next position report is delayed.

Forecast updates use observed hall calls and retain Phase 8 coverage semantics. In sensor mode the boarding size proxy is suppressed because the simulator's exact party count is private and a biased estimate would contaminate that statistic. The dashboard still displays simulation outcomes for evaluation. A cabin link outage affects transfer observations and telemetry independently of the building's hall feed. Sensor packets never replace actual service or safety events.

## Phase 10 building categories

The preset endpoint constructs a fully validated Scenario with floor, fleet, parking, demand and learning settings. The editor loads it as a draft. Applying a scenario persists its expanded values with a revision, so future template changes cannot silently replace a saved layout. Generation remains independent of fleet policy and service outcomes. The simulator rechecks authorization, load, availability, priority and floor constraints for each generated request using the existing service boundary.

The hospital preset uses separate public, staff and medical groups, with dedicated staff-only clinical service. The office preset combines full-service cars with a limited-stop express car and adaptive parking. The mall uses higher passenger capacity, group assignment and last-landing parking for continuous demand. Residential uses delayed adaptive parking. Hotels and teaching buildings provide additional common layouts. A custom scenario starts with three floors and a flat rate. All geometry still derives from the resulting signed floor numbers and car list.

Only the declared category, floor definitions and existing learning inputs reach the statistical prior. Changes to demand schedules, medical probabilities or future arrivals cannot directly update a prediction. Imported history must match the building category as well as name and floors. Unversioned category fields default to residential for earlier v1 scenarios.

## Phase 11 experiment path

The React Benchmarks dialog uses the existing authenticated-by-cookie viewer session. benchmark_api.py checks session and origin, limits one active calculation per worker and accepts up to 30 trials including healthy controls and at most 120 simulated minutes per trial. A background thread computes the report. Only the event-loop thread uses the SQLite connection. There is no live simulation state mutation. The CLI uses the same runner without the HTTP limits. Each demand trace is still subject to the generator's 1,000-call cap.

benchmarks.py generates immutable input parties once per demand seed. Every policy starts with a fresh simulation and LiveForecast. Scheduling sees the normal public inputs. Only benchmark_metrics.py joins completed events to evaluation truth. Summary comparisons check seed and trace equality before pairing. RunDetails.tsx renders the stored summaries without a second simulator. The live browser supports fresh scenarios only. Phase 12 owns production authentication, storage, quotas and deployment.

## Phase 12 runtime

For private hosted operation serve the frontend and API from a single HTTPS origin. operator_access.py authenticates configured roles before routing writes and issues a five-minute, process-bound ticket after session validation for each live connection. The authenticated account selects capabilities. The browser session determines the accessible scenarios, datasets, runs and reports. A simulated passenger role never grants application access.

The same Archive implements local SQLite and hosted PostgreSQL. postgres.py uses a dedicated psycopg connection and bound parameters. postgres.sql defines the initial persistent schema. The connection takes an exclusive advisory lock on startup and reconnect. Updates compare the saved cursor before advancing. Losing the worker invalidates stream tickets and the next authenticated view restores the committed event prefix paused. See CLOUD.md for operational constraints and DATA_SCHEMA.md for duplicate-command semantics.

## Shared-car service and research execution

Admission still caps each original request at the largest configured seat count. An admitted party may board in parts across eligible cars. The benchmark independently reconstructs each transfer after the run. At boarding it records the active assignment reason, passenger count and wait under (request ID, car ID, boarding millisecond). At exit it reconstructs the boarding instant from the ride duration and consumes that record once. A later assignment or rejection of waiting riders cannot change the record. Positive door and travel times separate successive visits by the same car. No offline ledger data enters dispatch.

The trace checker validates arrival totals, waiting balances, transfer floors, available open doors, timing, occupancy and capacity at transfers, then checks full drain. Seeded tests also check mass, access and per-call conservation across the event stream. A delayed sensor packet describes acquisition time and cannot replace current physical state.


Scenario building.engine selects legacy or opt-in collective service. Each active collective car keeps a pickup anchor and onboard portions with boarding timestamps. It commits motion one permitted landing at a time while serving a sweep. At a stop the safety layer unloads due portions and checks eligibility, rider capacity and weight before boarding. Residual riders retain their parent call, arrival time and priority. Passenger and mass accounting do not depend on sensor estimates. Public hall calls continue to expose origin and direction. Checkpoint recovery replays original inputs under the stored engine.

The horizon policy consumes minute projections covering 1, 5 and 15 minutes. Current forecast readiness gates all projections. The planner prices travel and direction through the active target and discounts coverage from busy cars with an estimated release time. With sensors enabled it uses public telemetry for candidate idle cars and omits private busy-car routing. The release projection is approximate. Parking runs after service and yields to passenger demand.

The experiment API keeps its synchronous response contract while the event loop awaits a separate interpreter with a stripped environment and a 60-second deadline. The existing one-job limit applies across sessions. Only the API process writes the report. The 3D view remains a lazy chunk with usable elevation during loading. The browser remembers a selected 2D mode across reloads.

## Offline forecast validation

The calibration command converts synthetic calls or a complete dataset export with independent monitoring records into seven weekly windows. Each local minute is a vector of hall calls by floor. An observed quiet minute has all zeros. An unobserved minute has no vector. The evaluator projects rates at block start, then advances one completed minute at a time. Validation chooses by horizon, calibration supplies an error radius and the final week measures both error and empirical interval coverage. The command runs outside the API, requires no database or network, and never writes model or controller state. See EXPERIMENTS.md for the protocol and input contract.

## Field observation boundary

A read-only archive route pins the calling session's dataset version and joins it with the original scenario revision. It checks the observation count against the import ledger. Database reads remain on the API owner. A thread serializes detached rows and the configuration into an in-memory ZIP with caching disabled. No model training or study evaluation occurs on the API. The offline reader checks the digests, version coverage, timestamps and row count. It combines recording intervals in UTC and maps each local study minute to the union. Only a full minute of monitoring permits an observed count. The preflight uses this exposure mask to identify available blocks, expected fallback and interval feasibility. It does not fit or select a model.

## Checkpoint concurrency and latency

The archive compares owner, latest run ID, previously persisted time and event cursor on each write. A replacement checks its predecessor within the transaction and rejects conflicting content for an existing building revision. PostgreSQL uses a single atomic UPDATE for an existing run without pending events, inputs, controls or a minute boundary. Other saves retain the full transaction. In-memory saved markers advance only after success. An uncertain write requires reload and replay. Storage calls remain synchronous.

## Recovery verification boundary

The staging drill exercises the production entry point on loopback without changing the application or production credentials. A TLS reverse proxy fronts one ASGI worker. The worker uses a schema-scoped PostgreSQL login and holds the database writer lock. The test harness alone manages the temporary cluster and backups. Browser recovery requires the original session and a fresh stream ticket. Exact archive equality and a new post-restore checkpoint are distinct checks.

## Two-car replay and elevation coordinates

The Pages build uses scripts/pages_replay.py to run the existing manual viewer and record snapshots every 100 simulated milliseconds. The snapshot determines each car's current landing, target and allowed motion interval. Both renderers use web/session.ts for travel interpolation. A paused view uses its exact snapshot time. In the 2D elevation, the cabin height is 86% of a floor band, so its lower edge sits 7% above the band boundary at a landing. This puts its center on the floor centerline. The 3D cabin already uses the shaft's actual floor pitch. Sensor acquisition and delivery times never set the animation clock.

## Portable scenario drafts

The live editor permits decimal inputs where the Scenario model accepts continuous quantities. Integer controls retain a step of one. Export checks visible form constraints and submits the entire draft to the same schema used by the configuration endpoint. This catches invalid values in hidden panels and overlapping schedule windows. All authenticated roles can validate their own draft through the same-origin POST endpoint. The handler only returns the normalized payload, so it requires no database write reservation. Import uses the existing revision-checked configuration path. Apply performs runtime demand generation and history lookup.

## Dataset snapshot reads

The archive resolves dataset ownership and the requested version before reading rows. Browser pagination, filtered downloads, provenance and study packages use a common version boundary. Each snapshot includes all additions through that version. The study package rebuilds the complete CSV and binds its digest to the source scenario revision and selected version. Imported calls supply arrival observations. Independent uptime records establish the minutes that can be counted as quiet.

## Fleet comparison boundary

The benchmark adapter applies policy overrides to a copy of the building, parking and sensor configuration. It forwards explicit passenger mass to the same simulation request interface used for live service. The simulator owns capacity checks, access, assignment and pickup release. The report records settings after overrides and compares them with the baseline. It never feeds comparison results back into dispatch. During telemetry loss the controller can still switch to eligible service by priority and car ID. Inspect assignment reasons to identify fallback service.

## Forecast time and recovery

LiveForecast rejects timestamps earlier than its last observed millisecond before changing call counts, time or monitoring state. Equal timestamps remain legal. The guard is reconstructed through ordered replay and the simulation clock. Forecast projections do not advance that clock. A feed outage at a minute boundary changes partial coverage on the first later tick even without events. Archive.save checkpoints that transition alongside the run time so replay can verify both SQLite and PostgreSQL records.

## Parking decision diagnostics

An optional observer receives only the simulated timestamp and frozen Decision after horizon scoring. The offline audit counts outcomes after warm-up and compares started moves with the existing event ledger. The observer has no return path into scoring. Existing event reasons and stored replay payloads remain unchanged. The audit normalizes the policy pair before building either simulation to prevent unrelated policy overrides from enabling sensors.

## Maintenance commands at one virtual instant

Headless callers can submit several commands before advancing the clock. Process work already due even if the fleet is idle. Commands in the availability stage run in submission order before physical transfers, calls and dispatch. Recheck active alerts as confirmation and restoration execute. If the last alert has cleared, cancel the pending confirmation. If an alert has reappeared on a confirmed order, leave the car offline. The dashboard already advances the current instant after individual operator commands.

The offline shared-car sensor audit has access to physical snapshots only for scoring. Position lookup still requires a current delivered heartbeat and an intact cabin link. Restoration of service and restoration of telemetry are separate transitions. Reconnecting a delayed channel requires a fresh sample before position-based ranking resumes.

## Research metrics and replay

The simulator and scheduler never receive evaluation results. After simulation, benchmark_metrics reconstructs waiting and onboard balances from events and computes origin waits from served portions. The research CLI checks conservation, distance and cutoff totals, then compares each policy with collective using paired seeds and traffic digests. The original full report remains available. Compact v5 exports preserve manifests, lock hashes, per-run digests, per-seed metrics, effective settings and paired intervals.

## Session lifecycle and durable completion

The single worker serializes commands, socket snapshots and periodic ticks. During playback, changes with events or at least one simulated second since the previous save trigger checkpoints. A running-to-stopped transition also saves immediately. Otherwise a silent final fraction of a minute could leave an obsolete forecast and a running archive record indefinitely.

A valid owner-scoped request refreshes last_seen, including archive reads. Live sockets also refresh it. Inactivity eviction and a graceful worker stop both pause playback. Shutdown first waits for the ticker to stop and then checkpoints each running session without advancing its clock or cursor. The next connection receives a full snapshot. Storage failures are logged and isolated by session. Hard termination still relies on the most recent durable checkpoint.

## Offline study review

The field CLI reads bounded private files once per invocation. With `--require-preflight`, it passes the same immutable bytes to the coverage check and the subsequent evaluator. The check uses the existing weekly window construction, archive validation and observation mask. Only matching reports reach scoring. The CLI includes the committed revision and lock digests in the comparison. It sends no data to the dashboard or runtime controller. The human reviewer retains the original frozen plan separately.

## Presentation boundary

scripts/presentation.mjs consumes the static dashboard, replay.json and three experiment tables. It packages a dashboard capture and a reduced trace in the offline slide deck. The playback control selects recorded frames and cannot schedule cars, submit calls or access the archive. No deployment or backend is needed to present.

## Configuration replacement

After validating the revision, the handler advances the existing viewer to the request instant before checkpointing it. A completed old run keeps its completion state. An unfinished one becomes replaced when the new run is saved. The two runs have separate time origins.

## Hosted recovery boundary

A logical database backup includes the session archives and experiment records. Cluster logins and platform secrets require separate provisioning. The staging test recreates the schema owner with a fresh password, restores before starting the single writer, and checks that the same browser cookies resolve to their original isolated histories. In-flight trips load paused. Operators resume the simulation explicitly.

## Recurring rush study • Phase 1

The existing forecast and parking interfaces accept separate version settings. The dashboard exposes them under Building and demand. Select automatic or hybrid mode, Forecast method → Recurring · 5 minutes, Parking policy → Predictive · 1/5/15 minutes, and Arrival probability → Gamma–Poisson. Changing the forecast method resets the half-life to that version's default. Apply the configuration to start a versioned run.

DemandModel owns the matching time slots. LiveForecast supplies observations and passes a read-only outlook to the existing simulator. A new run can use recent monitored evidence while it builds history. The live demand window remains capped at one day. Multiweek tests advance the model directly. Raw imported calls supply origin shares and do not establish monitoring uptime.

## Recurring rush study • Phase 3

The offline script scripts/rush_forecast.py reads only call IDs, origins and timestamps from the complete synthetic file. It converts observed minutes to five-minute bins and emits one feature row per issue time, lead and floor. A single CPU histogram gradient booster estimates the conditional mean count using a Poisson objective. Its output is an expected number of calls. Estimating how likely a lift is to be useful also requires a policy and a service evaluation.

The model shares evidence across leads. Floor, weekday and holiday are categorical. Local time and calendar refer to the target bin. Recent counts use only completed bins preceding the issue. Previous-day and previous-week counts refer to the target's local slot. Unavailable lag history is represented by NaN. All bins have known coverage in this fixture. A real sensor outage would require explicit exposure handling before using this workflow. Dependencies are development-only. The simulator and archived replays retain their original execution paths.

## Recurring rush study • Phase 4

The headless study injects a fresh `RushForecast` and `MedianParking` into Simulation. Training and historical binning happen in scripts/rush_live.py. The controller sees the current forecast and virtual time. Only the simulator receives queued arrivals. The study class extends LiveForecast and uses the same observed call, coverage, scoring, snapshot and boarding lifecycle. The scorer runs before appending each completed minute. Predictor inputs exclude the entire current five-minute bin. Legacy forecasts still use their original scoring path.

The model is frozen. Each local five-minute boundary refreshes three projections, using either the fitted estimator or an expanding same-weekday average. Each bin supplies a constant rate across its five minutes. The 15-minute interface repeats the third rate for up to four trailing minutes between refreshes. Placement uses only the current and next bins. The reported Poisson count and categorical spreads are distribution assumptions, without empirical calibration. Weekly zero probabilities are clipped to 1e-15 for log scoring only. The synthetic history must be complete. A censored minute disables predictive moves for the rest of that run. Recreate this research predictor from its inputs and event history. Its inherited statistical checkpoint alone cannot restore the estimator.

The solver in floorcast/parking.py enumerates eligible destination tuples, including staying still. The objective is the sum across origins of predicted call share multiplied by distance in floors to the nearest car that can serve that origin. Unreachable origins contribute no choice-dependent cost. For one car the minimizer is a weighted median. For several it is the discrete p-median. Equal distances favor less total travel time, then floor order. Moving cars reserve their destinations and cooling cars stay fixed. This models origin coverage, without future destination, party or role information. Passenger eligibility remains the dispatcher's responsibility.

The simulator checks idle cars immediately and every 30 simulated seconds, with earlier checks for departure, cooldown expiry or bin boundaries. At the longest accessible fleet trip time plus one review interval and a five-second margin before the next bin, it switches to planning for that bin. Departure is due one trip time plus the margin before the boundary. A later change in availability can cause a later departure. Actual dispatch precedes parking at identical times and can interrupt a move at its next accessible landing. Cooling prevents further empty moves for 120 seconds after landing while leaving passenger service available.

## Recurring rush study • Phase 5

The offline runner in scripts/rush_study.py generates a fresh synthetic CSV per seed, trains on that seed's history and replays immutable daily request tuples through five fresh simulators. A bounded process pool parallelizes independent seeds. Worker-local model fitting uses one thread. Single-issue inference sums only the recent twelve bins needed for its longest rolling count. Daily and weekly lag slots remain indexed by absolute local time. The paired study uses the same estimator and observation lifecycle as Phase 4.

The simulator delegates median decisions through MedianParking.plan. Only the study's Oracle subclass receives a tuple of future times and origins. It uses binary search to select the first strictly later call, ignoring destinations and subsequent traffic. Other policies observe calls only at arrival. The test observer independently compares each arrival tuple and uses floorcast/benchmark_metrics.py to check passenger balance through drain. Cohort scoring is separate from control. It retains portion-level boarding times so a partially boarded party contributes the correct passenger weights.

Results include generator input digests, chosen model sizes, passenger denominators, window counts and the number of passengers still waiting or aboard immediately before each cutoff, summed across that seed's windows. This left-limit convention keeps all events on a boundary in the following window. The existing v5 benchmark instead includes transfers at the cutoff instant. No benchmark schema changed.

## Recurring rush study • Phase 6

The Pages build runs scripts/pages_comparison.py in the build environment. It trains from the committed office history and passes one immutable arrival sequence to two fresh simulators. Each track stores cabin changes as local elapsed milliseconds, floor, occupancy, activity and target, plus changes in waiting, exits, cumulative passenger-weighted mean boarding wait and empty floors committed at departure. The script stores calls once, records forecast shares every five minutes and keeps timestamped parking reasons. No trained model or Python runtime is sent to the browser.

web/Comparison.tsx selects the last change at or before the shared playhead, including the last of simultaneous events. Only a recorded moving segment interpolates, from the departure floor to the target over the actual recorded interval. Seeking reconstructs both sides from the same elapsed time. Cabin labels show passengers aboard. The chart uses the forecast current at each bin opening. Decisions can use the next bin as predicted earlier. Their logged estimates remain tied to departure time.

The static root loads comparison.json. The optional ?classic route retains the original manual replay, loads replay.json and exposes the existing forecast panel. The FastAPI build continues to select the live session. Neither Pages route requires an API, database or open socket.

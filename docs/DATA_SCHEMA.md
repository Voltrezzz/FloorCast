# Event and storage contracts

Phase 1 implements [hall-call v1](../contracts/hall-call.schema.json) and immutable in-memory Request, Event and Car records in floorcast/domain.py. Internal events contain a per-run sequence, elapsed time, kind, private request ID, car snapshot and optional wait or ride duration in milliseconds. Public calls use separate sequence numbers and generated IDs. The fixture run label is reused across resets. Scope IDs to one simulation run until persistent identity is added. See [shared fixtures](../contracts/cases.json). Its closed field set rejects controller inputs containing hidden destinations or counts. An ID is an opaque reference. Never encode private information in IDs or derive the public sequence from the number of private events.

## Proposed records

- Internal event key (run_id, seq), with building_id, config_version, version, kind, time_ms, source, recorded_at, optional correlation IDs and a typed payload. Use elapsed integer milliseconds from the run epoch, UTC ingestion time, building timezone for calendar buckets and a strictly increasing per-run sequence for ties. Each filtered stream has its own contiguous cursor. Deduplicate retries using source and source_event_id within a dataset.
- Private arrival carries request_id, origin, destination, party size, category and urgency. A hall call reveals origin and direction only plus envelope identifiers. Validate floor membership and feasible direction against the building. Check ordering and effective time in the engine. JSON shape cannot enforce these.
- Service events link request, car, group and assignment. Emit assignment, departure, landing, door, boarding, exit, cancellation, availability, maintenance, fault and idle/reposition changes. Include actual transferred counts and occupancy privately. Record reason, policy version and visible cost components for decisions. Derive durations from linked timestamps.
- Measurement events include sensor, location, observed time, available time, units, nullable value, confidence and status. Distinguish missing, estimated and measured counts. Retain raw and fused values separately. Track model update cutoff and version.
- Dataset metadata retains source type, import ID, mapping, timezone, validation errors, row lineage and transformations. Keep synthetic, manual, imported and measured sources distinguishable. Preview before transactional import. Preserve prior configuration versions.
- Store building versions, run manifests, events, checkpoints, model parameters and experiment results in one logical database. Index by run and sequence, building/time and car/time. Reference immutable versions. Keep private evaluation data inaccessible to policy queries.

## Recovery target

Commit a batch and its durable cursor together under an expected-version check. A checkpoint references that committed prefix, configuration, clock, outstanding commands, waiting passengers, car states, deadlines, generator states and model versions. Store serializable domain records. Reconstruct scheduled work from explicit deadlines or replay from the original seed and logged external inputs. SimPy generator frames are unsuitable as durable snapshots.

After restart acquire exclusive run ownership, validate versions and replay committed inputs to the cursor with external side effects suppressed. Compare reconstructed state against the recorded digest before accepting commands. Fail closed on gaps or mismatches. Resume paused so host sleep cannot add simulated time. Test failure before and after commit, duplicate submissions, corrupt checkpoints and full replay equivalence before enabling hosted writes.

## Phase 2 public projection

See floorcast/viewer.py and web/session.ts. The cursor orders snapshots across reset within a session. Log seq numbers restart with the simulation. Each log entry includes kind, elapsed milliseconds, sequence, floor and current travel target. Private request labels and pending future demand stay server-side. A hall call exposes pickup only. A motion interval includes start_ms and end_ms and exists only during movement. Floor numbers and available capacity come from the residential fixture.

Waiting counts accepted arrivals that have yet to board. Served counts exits. Floor totals count boardings and exits at that landing. Wait statistics include only boarding events and return null for an empty sample. P95 uses nearest rank. Empty travel counts floor intervals on completed empty movements. These are run metrics, independent of the most recent 32 log entries.

## Scenario JSON v1

The exported file contains schema_version, building and demand. The building holds metadata, ordered floors with stable numbers, purposes and initial occupants, floor height in centimeters, car capacity and travel and door timing in milliseconds. Demand holds the mode, seed, local ISO minute, window in minutes, intensity in trips per person per hour and maximum party size.

The session revision orders configuration edits. The snapshot cursor orders playback updates. Neither is embedded in an exported scenario. PUT /api/config expects the current revision alongside the scenario and responds with the new paused run. Automatic and hybrid configuration caps synthetic requests at 1,000. The initial occupancy configuration is a prior. Waiting, boarded and exited are observed simulation counts.

## Phase 4 datasets

`scenario_versions` stores immutable scenario JSON per session and revision. `runs` references a version and stores the virtual checkpoint, cursor, speed, state and UTC creation time. `run_events` uses a run-local sequence and records demand or service family, source, simulated milliseconds, observed floor and UTC ingestion time. Public history uses generated call references and retains observed direction, movement, waits and rides. The private arrival contains the simulator destination and party size. Policy inputs remain restricted to the existing hall-call contract.

`datasets` ties each active source name to a scenario revision. `imports` records sequential versions, filename, source timezone, detected column mapping, SHA-256 of the original bytes, rows added and UTC ingestion time. `observations` records normalized fields plus batch version and file row. Archiving closes a source dataset so a new import can begin a new version series. Existing observations remain queryable.

| Canonical field | Examples of accepted headers | Rule |
|---|---|---|
| source_event_id | Event ID, id | Required stable source-record identifier |
| observed_at | Timestamp, time | Required date and time normalized to UTC |
| origin | Origin Floor, from_floor, floor | A floor in the active scenario revision |
| destination | To Floor, destination_floor | Optional distinct floor |
| direction | Direction, requested_direction | Up or down. May be inferred from destination |
| count | Passengers, passenger_count, party_size | Optional positive integer. Missing stays null |

CSV and JSON use UTF-8. Excel uses the first worksheet with a header row. Use explicit UTC offsets or provide an IANA zone for naive timestamps. Ambiguous or nonexistent local times need an explicit offset. Formula cells must be converted to values. An import supports up to 1 MiB and 2,000 rows. A dataset holds up to 10,000 observations. Preview exposes a sample of up to 20 normalized rows and up to 20 errors alongside aggregate counts. Exact duplicates skip insertion, conflicts block the batch. The confirmation is bound to the file digest, scenario revision and current dataset version.

### HTTP surface

Obtain the private session cookie from GET /api/view. GET /api/archive lists runs and revisions. GET /api/archive/runs/{id} lists observed events with after, floor, kind, source, limit and format. GET /api/archive/scenarios/{revision} returns scenario JSON.

POST /api/dataset-import accepts raw file bytes and query parameters source, filename and optional timezone. Send the same file and parameters with X-Import-Preview set to the returned token to commit. A stale preview returns 409. Invalid data returns 422. GET /api/datasets lists sources, versions and counts. GET /api/datasets/{id} supports after, floor, direction, limit and format. GET /api/datasets/{id}/imports returns lineage. POST /api/datasets/{id}/archive closes the dataset while preserving its rows. Browser mutations require the existing same-origin session.

## Phase 5 fleet extensions

Scenario JSON v1 accepts optional building.cars and building.policy. Empty or absent cars uses single-car FCFS and building-level capacity and floor_ms. With 1–4 profiles the array order defines stable E1–E4 identities within the revision. Policies are group (default), nearest and directional. Profiles set capacity, rated_kg, floor_ms, start, group, roles, available and floors. A null stop list permits all floors. Explicit stops must include the starting floor and at least one other distinct landing. Floor staff_only restricts both endpoints. See floorcast/config.py for ranges and defaults.

Manual commands may specify role (passenger or staff), group (passenger, staff, service, express or null for any), urgent (boolean) and load_kg (total party mass). These are simulated inputs. They confer no application privileges. Synthetic requests use ordinary passenger access and unrestricted group selection. Headcount above every cabin's capacity is invalid input. A valid party without a compatible elevator receives a terminal unserved event. Its public count is zero, as on arrival.

Snapshot cars contains id, car state, group, capacity and optional motion per cabin. Top-level car, capacity and motion still describe E1. Unserved counts calls. Waiting and served count passengers. Fleet event logs and archive rows include nullable car_id and reason. Assignments identify the rule, effective priority, pickup floor, distance and approach time. No car owns arrivals or unserved events. Internal single-car records prior to this extension default both new fields to null during replay.

On first open, SQLite user_version 1 advances to 2 transactionally by adding role, service_group, urgent and load_kg to run_inputs. Existing commands receive the original passenger defaults. Existing event rows stay intact. Back up a retained database before upgrade. Older servers cannot open version 2.

## Phase 6 forecast contract

Scenario v1 accepts a `learning` object. Omission preserves the default pure start. Parameters are independent of traffic generation.

| Field | Values | Default |
|---|---|---|
| cold_start | pure or prior | pure |
| prior_calls_hour | 0.1–6,000 | 30 |
| prior_strength | 0.1–100 equivalent calls | 3 |
| half_life_minutes | 1–1,440 covered minutes | 30 |
| history | null or dataset_id, version and IANA timezone | null, timezone defaults to UTC |

For history, use the current session's dataset and the same building name and ordered floor definitions. The server loads only origins and observed times through the chosen import version. It converts the scenario start to UTC and filters strictly before that instant. Ambiguous or nonexistent local start times are rejected. `history` is a session-local reference, so transferring a scenario to a new database requires selecting the intended data again. Archive or later additions leave older version prefixes available for replay. Imported records carry no verified coverage duration.

The REST and WebSocket view now includes `forecast`. Fields include version, status, fallback, calls_per_minute, count_sd, passengers_per_minute, observed_calls, historical_calls, minutes, boarded_parties and shifts. Floors carry number, probability and sd as fractions. Scores report the minutes and calls actually scored, MAE, origin log loss and top-floor calibration error. Unavailable numbers are null. Observed calls include the open minute. Minutes count only covered, closed intervals.

SQLite user_version 3 adds `demand_models`, keyed by run_id. Parameters hold model version, cutoff, discounted hourly statistics, recent windows, drift state, partial counts, boarding totals and accumulated scores. The public forecast column stores the corresponding snapshot. The archive writes this row in the same transaction as inputs, events and the clock whenever a run starts, events occur or a minute closes. Replay verifies both stored payloads. A mismatch fails recovery. Older runs can replay without the new row. The next event or minute boundary creates it for an active legacy run.

GET /api/archive/runs/{run_id}/forecast returns the owner's last saved public forecast. Missing, unowned or pre-upgrade snapshots return 404. The archive exposes a Forecast JSON download when has_forecast is set. Back up a retained archive before opening with newer software.

## Phase 7 parking contract

Scenario v1 adds an optional `parking` object. Omission selects the last-landing baseline. The editor, configuration endpoint and JSON import share these settings.

| Field | Default | Interpretation |
|---|---|---|
| policy | last | last, lobby, fixed, adaptive or immediate |
| idle_seconds | 180 | Initial observation, 1–3600 simulated seconds |
| min_seconds, max_seconds | 30, 360 | Ordered adaptive bounds in 1–3600 s, enclosing the adaptive default |
| cooldown_seconds | 120 | Earliest new move after an empty parking landing, 0–3600 s |
| move_cost | 0.25 | Travel time multiplier, 0–5 |
| min_benefit_ms, hysteresis_ms | 500, 750 | Base margin and extra reversal margin, each 0–60000 ms |

REST and WebSocket snapshots add `cars[].parking` with nullable since_ms, deadline_ms, target and reason. Times are absolute virtual milliseconds. The reservation target is the planned parking destination. The car's ordinary target is its next physical landing. Fleet totals include parking_moves (started journeys including interrupted ones) and parking_floors (completed floor intervals). Parking distance also contributes to empty_floors.

Run events with source and family `parking` have a car ID, no request reference and zero passengers. A parking_decision records a hold. A parking_started event records a chosen move. Each segment emits parking_departed and parking_landed. A parking_cancelled event records interruption by assignment during observation or en route. The archive filter accepts `?source=parking` for JSON and CSV. The public reason includes the inputs behind a scored choice. Legacy single-car last-floor event records retain their old shape. No SQLite migration or new credentials are required.

## Phase 8 maintenance inputs

The owner-scoped control endpoint accepts an action of `maintenance` containing a nested `maintenance` command.

| Command kind | Fields | Effect |
|---|---|---|
| withdraw | car_id, reason, optional start_ms and end_ms, optional confirm_fault | Record a controlled withdrawal now or at a planned virtual time. Confirmation requires an active alert and starts immediately. |
| restore | car_id | Cancel a scheduled order or restore an offline car. For a confirmed fault, clear active alerts first. |
| diagnostic | car_id, signal, reading, optional reference_count | Classify a simulated observation. A reference_count supplies independent occupancy evidence. |
| coverage | online | Mark the building hall-call feed available or unavailable. |

In a batch at the same virtual time a cleared final alert cancels pending fault confirmation with `maintenance_cancelled`. A new active alert before confirmed-fault restoration emits `maintenance_restore_blocked` and preserves the order. Both events use the maintenance family.

Car IDs are E1 through E4 when present. Start and end are integer virtual milliseconds. Omit start for now and end for explicit restoration. End must exceed start. Reason is trimmed and limited to 120 characters. A run accepts up to 1000 maintenance controls. Reset creates a new run with the scenario's original availability.

View snapshots add a maintenance object to each cabin with status, since_ms, reason, start_ms, end_ms, confirmed_fault and faults. Fleet maintenance includes feed_online, censored_minutes and the latest 16 operational events. Source and family `maintenance` identify controls, alerts and availability transitions in run-event export. Those rows carry no passenger reference. `pickup_released` retains the original passenger request in the service event stream. Filter with `?source=maintenance`.

SQLite user_version 4 adds `run_controls` with run_id, seq, time_ms, after_requests and validated command JSON. The control ledger and its resulting events, model and run cursor save together. Replay merges controls with manual requests by acceptance order even at the same virtual timestamp. Pending scheduled starts and ends are reconstructed from the controls. Cabin state and model parameters verify against the persisted trace. When there has been a hall feed gap, the model checkpoint includes censored minutes, current feed state and partial-gap status. Phase 7 and earlier payloads retain their previous comparison shape when continuous coverage applies.

## Phase 9 sensor records

Scenario v1 accepts optional `sensors`. Defaults are enabled false, seed 17, delay_ms 0, miss 0.05, reverse 0.01, false_positive 0.02, outage 0, average_kg 75, noise_kg 5, cargo_kg 0. Channel switches counter, depth, load, lobby and telemetry default to true. Probabilities range from 0 to 1. Latency is bounded at 60,000 ms. Existing archives omit this opt-in block and replay with instruments disabled.

The REST and socket snapshot carries nullable sensors. Its cabins map exposes the last delivered reading, bounded estimate, sample_ms, rated_kg, telemetry and current flag. A reading carries entered, exited, depth and kg. The estimate includes standalone counter and weight estimates, fused riders, confidence and reconciled. Telemetry carries a sampled landing, door state, event heartbeat and timestamp. Queues map floor numbers to observed waiting people, sample_ms and confidence. A missing floor or null reading means unavailable. The sensor time is the acquisition instant. A packet becomes visible only upon delivery.

SQLite v4 stores sensor_sample events with source and family sensor. Filter the run endpoint with `?source=sensor`. The reason column contains a JSON packet, time_ms is delivery time, request_ref is null and target is suppressed. Sensor rows with unavailable position have null public floor and use -6 internally outside supported floors for the existing non-null index field. Recovery reconstructs delayed callbacks and channel states from the scenario seed and ordered inputs and checks saved event equality.

## Phase 10 profile fields

GET /api/presets/{category} returns a fresh Scenario v1. Supported values for building.category are residential, hospital, office, mall, hotel, education and custom. An unknown path category returns 422. The read has no session side effects. Apply through the existing revision-checked PUT /api/config. New service group values are medical, freight and custom. A group label alone grants no floor access.

| Demand field | Meaning |
|---|---|
| periods | Up to 24 nonoverlapping windows, empty by default |
| off_peak | Rate multiplier outside custom periods, 0–10, default 1 |
| staff_share | Probability of staff status on a regular trip, 0–1 |
| medical_share | Probability of an authorized medical party, 0–1 |
| urgent_share | Probability of urgency conditional on a medical party, 0–1 |

Shares default to zero. Staff and medical generation require an explicit fleet. A period specifies days (daily, weekdays or weekends), start_hour (0–23), end_hour (1–24), multiplier (0–10), optional origin and destination purpose labels and preference (1–100, default 6). Use two windows across midnight. A zero multiplier pauses generation within a window. Unmatched purpose labels have no effect. A residential building without custom windows retains the historical weekday, weekend and night model. Category, demand and fleet settings persist inside the existing scenario JSON. SQLite remains at v4.

## Experiments

POST /api/experiments accepts Manifest v1. Required scenario includes all settings and the synthetic calendar. Defaults are seeds [17,42,91], ordered policies [nearest,group,adaptive], no warm-up, 60,000 ms starvation and no withdrawal. Set train_minutes and validation_minutes explicitly for chronological studies. Up to ten distinct unsigned 32-bit demand seeds override the scenario demand seed. Sensor seed remains fixed. Policies are deterministic. The optional withdrawal is a scheduled Withdraw command. Manual demand, pinned histories and empty test windows are rejected.

GET /api/experiments lists the current cookie owner's summaries. GET /api/experiments/{id} returns the report, with ?format=csv for per-run metric rows. The additive experiments table stores id, hashed owner, recorded_at, building and JSON report, independent of the v4 viewer replay tables. History is recoverable with the original session and retained database. Export JSON for portability. Local storage alone cannot provide permanent cloud retention.

Reports contain the expanded manifest, Git revision where available, lockfile SHA-256 hashes, runs in seed then policy order, optional healthy controls, comparisons, maintenance_effect and timing in run then control order. Each run includes arrival and event digests, end_ms, test calls, cars, peak_queue, parking, minutes and metrics. Digests support exact comparison of regenerated streams. Raw streams are regenerated on replay. Null indicates missing evidence.

## Phase 12 hosted archive

PostgreSQL schema 1 uses the same event and replay contracts as SQLite v4. Identity columns and BIGINT counters support long simulated times. A dedicated connection holds a database advisory lock. Saving checks the last durable cursor and commits events, inputs, controls, model and run state in one transaction. New run inserts use RETURNING. Manual input order follows the numeric manual request suffix. On recovery verify replay and require a matching model for PostgreSQL. Older SQLite runs can lack a model. No write automatically copies or deletes an existing SQLite archive.

Authenticated POST and PUT requests require the exact Origin. With PostgreSQL supply a fresh Idempotency-Key of 16–80 letters, digits, underscores or hyphens for each logical action. The browser uses UUIDs. mutation_log reserves (hashed browser owner, request key) before dispatch and records role, method, path, UTC time and HTTP result. Duplicate keys return 409. Null status means the result is unknown, including a possible committed write. Check history before deciding whether to issue a new command. This provides at-most-once dispatch for one key. Failed authorization is rejected before reservation. A signed five-minute cookie bound to the session authorizes the WebSocket upgrade. Reconnects refresh it through authenticated GET /api/view. Restart clears the signing key.

## Field study package

GET `/api/datasets/{id}/study.zip` returns a private, unfiltered snapshot for the owning browser session, including archived datasets. Other sessions receive 404. A count or version total inconsistent with the import ledger returns 409. Query filters on the regular CSV export do not affect this ZIP. No schema migration.

The ZIP contains calls.csv, study.json, an empty uptime.csv template and instructions. The optional archive object on a study binds revision, version and the normalized CSV digest to the frozen configuration. Only demand.starts_at and demand.minutes are excluded from the configuration digest. Supply timezone and the window explicitly. Legacy studies continue to accept explicit coverage ranges. Use either ranges or an independent uptime CSV. See [the field guide](FIELD_STUDY.md).

## Benchmark manifest v3

Version 3 was the previous dashboard and CLI preset format. Omitted versions still mean v1. Saved v1 and v2 manifests retain their response shapes. Version 3 keeps v2 cutoff metrics and adds the assignment reason to each collective `calls[].portions[]` object. The parent ID identifies demand. Each portion represents a completed boarding and exit with car, group, count, wait_ms, ride_ms and reason. A rejected remainder appears in unserved_people with the rejection reason and originally requested group on the parent. Parent car and reason are final disposition fields and cannot explain every portion.

The inspector filters service rows first and counts distinct parent IDs in the result. People include rejected riders. Served portions exclude the rejection row. Group and elevator filters both identify rejected riders as Unserved. For older mixed or split reports, the inspector marks missing assignment details unavailable. No stored event or database migration is required.

## Draft validation for scenario export

POST `/api/config/validate` accepts Scenario v1 and returns the normalized scenario or HTTP 422 with field errors. It has no database or simulator side effects. Hosted authentication and origin checks apply to all roles. The route requires no mutation key. PUT `/api/config` still enforces operator access, revision checks, session history ownership and runtime demand limits. Scenario files carry a history reference only. A different session may need its own matching import.

## Reproducing a dataset version

GET `/api/datasets/{id}`, its `/imports` route and its `/study.zip` route accept an optional positive integer `version`. Omitting it selects the latest version. A request for version N includes all observations or imports from 1 through N. A version above the dataset head returns 404. Zero and negative versions return 422. For paginated reads, supply the same version on every page. The study package pins the selected version and the dataset's original scenario revision. Archived sources remain accessible to their owner.

Text timestamps use calendar dates, hours and minutes, optional seconds with up to six fractional digits, and a valid offset or a supplied local timezone. For example, 2026-01-05T10:00+0530 and 2026-01-05T04:30Z describe one instant. The importer rejects offset minutes above 59 and precision beyond microseconds before deduplication. Duplicate recognized JSON keys and aliases for the same column cause a row error. A missing or null direction can be inferred from a valid destination. Boolean and numeric directions are invalid.

## Benchmark manifest v4

Version 4 introduced effective fleet settings. Versions 1–3 keep their earlier report shapes. Each v4 run and healthy reference includes an effective object with dispatch, engine, sweep_to_terminal, parking, sensors and lobby. The CSV flattens these settings into columns. The sensor flags describe system and lobby enablement. Individual channel switches remain in the scenario. Each policy comparison lists changed setting names relative to the first policy. An empty list means the same configuration across these six dimensions. The separate maintenance contrast varies availability.

## Benchmark manifest v5

New dashboard studies and CLI presets request v5. Omitting the version still selects v1. Explicit v1–4 inputs preserve the earlier report and comparison contracts. The original v2–4 starvation comparison did not condition on matching service. Use v5 to evaluate this outcome when service differs.

- The test cohort includes arrivals at or after the training and validation cutoff and strictly before the demand end. An exit or rejection exactly at demand end resolves that passenger. A passenger boarded by then who has yet to exit contributes to onboard_at_cutoff. The remainder of unresolved_at_cutoff is waiting_at_cutoff. Window throughput counts completed test-cohort exits per test hour. The older throughput field includes drain time in its denominator.
- occupied_floors counts car travel with at least one rider. Empty and occupied distance include segments departing at or after the test start through final drain, regardless of passenger arrival time. Distance is counted once per car segment. Energy proxy is total distance plus 0.25 floor equivalents per opening.
- worst_origin_ms is the largest passenger-weighted mean wait over pickup floors with completed riders. A floor with no service has no observed wait. Inspect unserved_people alongside it. Journey time includes wait and ride.
- Paired wait, p95, journey, worst-origin and starvation contrasts require equal served counts for every parent request in each seed pair. Unmatched pairs remain eligible for rejection, backlog, throughput and movement comparisons. Missing metrics contribute no pair. Check pairs before interpreting means or intervals. Forecast MAE and RMSE measure one-minute hall-call counts.

The optional CLI research output uses the same v5 manifest. Its compact JSON contains per-seed metrics and hashes rather than full event details. Reconstruct full reports with the manifest CLI. The dashboard compares against the first selected policy. The compact research summary always uses collective as the reference.

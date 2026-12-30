# Decision log

## Phase 0 — implemented tooling

- Python 3.12 and Node 24 were available in Cloud. Use pinned uv with uv.lock and npm ci with package-lock.json. Keep caches in ignored .tools because the home cache was read-only. Container tags track compatible patches. Repeatability covers locked packages, not a byte-identical OS.
- Use draft-07 JSON Schema with Python jsonschema and TypeScript Ajv for the first observable event. Two validators share examples to detect cross-language drift. The extra test dependency buys early feedback on the API boundary.

## Phase 0 — approved foundation

- Use a single SimPy writer and a separate visible stream. Explicit ordering and replay simplify debugging. Throughput per run is limited by that writer. Parallelize independent experiments first.
- Use integer virtual milliseconds, a closed conventional hall-call projection and FCFS first. Validate ordering and floor constraints in the domain layer. The initial uniform travel fixture is a testing assumption.
- Keep versions and event prefixes for recovery. Start with deterministic replay, adding checkpoint acceleration after equivalence tests. PostgreSQL is required before durable hosted use. Authentication provider, realistic calibration, fault evacuation rules, optimization weights and service sizing remain open.

## Phase 1 — headless implementation

- SimPy orders timeouts. A stable stage sort handles ties. A marker at the requested horizon lets the clock drain same-time work including service callbacks. SimPy's numeric run limit would exclude events exactly at that instant.
- Capacity one permits a non-preemptive FCFS queue. Private IDs can contain hints, so the engine assigns opaque call IDs in observed order. A separate lookup joins an assignment to the rider. This prevents both private labels and advance bookings from affecting priority.
- Reset starts an empty fixture. Replaying the same manual inputs makes execution reproducible without storing a duplicate command log. Timed faults, multi-car eligibility and durable replay belong to later gates.

## Phase 2 — visualization

- Use a single in-process monotonic ticker and isolated browser sessions with same-origin controls. This provides repeatable independent demos. Multiple workers, durable storage, user identities and hosted permissions need later gates.
- Send bounded full snapshots. The additional bandwidth buys simple recovery after lost updates, including mid-trip reconnects. The 32-entry log is a view, with history storage planned in Phase 4.
- Use an orthographic, procedurally drawn React Three Fiber model. Batch structural outlines and load WebGL code only for the 3D view. A horizontal label overlay preserves readability. A separate 2D elevation covers missing WebGL and slower hardware.
- Keep the approved L0–L2 trip as the initial paused run. L0 is labelled Lobby and L1–L2 Residential. Cabin positions use uniform floor travel time from the engine. Architectural dimensions, balconies and stairs are illustrative. Adaptive metrics and predictions depend on later phases.

## Phase 3 — scenario configuration and demand

- Use main as the primary workflow per the owner's instruction. Run checks before a normal push and verify the main workflow after it.
- Keep an immutable scenario document at schema version 1. Applying a validated configuration starts a new run and increments the session revision. Require the editor's revision to prevent simultaneous edits from silently overwriting each other. Export before replacing a scenario if it needs to be kept. Durable revision history belongs to Phase 4.
- Keep one car and non-preemptive FCFS for the current phase. Configure floor height and time per floor independently to allow synthetic timing experiments. A party occupies the car for one trip and boards together.
- Generate a bounded list of seeded trip intentions before starting playback. Compute demand from elapsed virtual time and a local calendar supplied with the scenario. The synthetic population tracks intended relocations when a call is generated. Simulated arrivals remain independent of dispatch speed, queue length and browser rendering.

## Phase 4 — durable local archive

- Use SQLite for the single-worker development server. Commit manual inputs, event batches and virtual time in one transaction. Replay from immutable scenario and seed instead of serializing the engine's queued Python callbacks.
- Each session stores versions and runs separately from imported observations. Replay can verify both the private event stream and the public projection. Imports never enter the FCFS queue or become synthetic scenario inputs.
- Bind import confirmation to the file, active revision and dataset version. Merge exact duplicates by source ID, reject different observations with the same ID, and record intentional replacement by archiving the old dataset. Keep missing counts as unknown. Convert timestamps to UTC and retain the input zone and file lineage.
- Persist beside the checkout in a gitignored file by default. An explicit FLOORCAST_DATABASE path supports retained local disks and backups. Real deployment authentication and PostgreSQL remain future gates.

## Phase 5 — multi-elevator scheduling

- Use an optional fleet of up to four cars for this first group controller. This keeps the subset search bounded and fits the current procedural building width. Separate car profiles from shared building door timings. Existing single-car scenarios keep their FCFS contract.
- Keep access and capacity checks inside the engine. Use the resulting eligible IDs and declared urgency as dispatch inputs alongside hall-call v1. Group selection and role permissions are independent. A staff-labelled group requires explicit staff-only roles to restrict access. Manual role selection is a simulation control.
- Preserve non-preemptive service and one party per car. Reconsider queued calls as a batch when cars return. Never replace an onboard obligation. Dynamic withdrawals belong to Phase 8.
- Use a fixed synthetic 75 kg per passenger when no total load is supplied and a 60-second waiting promotion for baseline fairness. Neither value is a calibrated real-world estimate. Log the pickup cost. Evaluate full parking and energy objectives in their respective phases.
- Persist manual service requirements through an additive SQLite migration. Keep replay compatible with older rows and serve the existing single-car Pages replay unchanged.

## Phase 6 — adaptive demand learning

- Use versioned statistical models with one model per run and immutable scenario settings. Reset reproduces the same cold start or pinned history. Reusing earlier simulations automatically would train on future calls when replaying a seed. Imported history is an explicit choice.
- Base floor demand on one observed pickup per hall call, including denied calls. Admit party size only at boarding. Estimate rider flow from the average observed party size and predicted call rate. Waiting and denied parties can bias this proxy. A future counting model needs its own uncertainty and missingness handling.
- Learn rates on complete minutes of monitored automatic or hybrid demand. Avoid treating service time in manual mode, end-of-run drain or gaps in imported files as demand exposure. Keep current-minute locations useful for the live next-origin display while scoring only predictions made from earlier bins.
- Make priors, recency and evidence inspectable. Use interpretable weighted counts, explicit uncertainty and a two-window shift detector. The category assumption is residential. Keep advanced categories and group-specific forecasting pending. No new packages, paid inference, optimization or parking.
- Preserve the single-writer recovery design. Commit a model checkpoint alongside events and replay to verify it. Scope historical training to an owner, matching building, dataset version and strict time cutoff. A configuration change leaves the preceding run's model and event history intact.

## Phase 7 — predictive parking

- Preserve the last-landing policy by default so existing scenarios and archives retain their original traces. Add delayed lobby return as a conventional comparison and immediate predictive movement as an explicit experiment. Fixed and adaptive prediction share the same destination rule and default 180-second observation setting.
- Run forecasts alongside simulation events. Waiting for the viewer to finish collecting a playback batch would give timers stale observations at higher speeds. Recheck priority after each same-time callback. Direct assignment invalidates the timer even when its expiry is already in the queue.
- Score the marginal benefit to the group, with deterministic reservations, restricted stops, an uncertainty deduction, a travel charge and a reversal penalty. The forecast is building-wide. This inexpensive greedy approximation makes each individual decision auditable. It offers no guarantee of globally optimal placement.
- Separate empty movement from passenger assignments and let the dispatcher reclaim a car at its next permitted landing. Preserve service and door invariants. Keep the last actual direction for directional dispatch. Apply cooldown only to speculative moves.
- Use the existing v3 archive and expose parking as a separate event source with no passenger reference. Record observed outcomes separately from estimates. Treat floor distance and weighted travel time as movement proxies. Physical energy calibration, maintenance and full benchmarking remain later work.

## Phase 8 — controlled withdrawal and censored learning

- Use one work order per elevator. Withdrawal starts at a virtual timestamp and disables new assignments before same-time dispatch. A scheduled order can be cancelled. Early restoration requires an offline cabin. A confirmed fault requires a healthy reading for each active signal before operator restoration.
- Preserve existing committed motion and door cycles in virtual withdrawal. An unboarded request can be assigned elsewhere while the empty cabin settles. An onboard request must finish before the car goes offline. The simulated diagnostic rules classify observations. They do not model mechanical failure physics.
- Score demand from complete monitored minutes regardless of whether riders are served. Treat a partial or full hall-call feed outage as a missing interval. Use the explicit missing-data path in the predictor to reset recent evidence while retaining earlier learned statistics.
- Store accepted maintenance controls and their position among manual requests in SQLite v4. Reconstruct schedules and state by replay. Keep writes under the current session and same-origin checks. Preserve archived event evidence for research and recovery. Production operator roles remain a deployment concern.

## Phase 9 — virtual sensors

- Opt in per scenario to preserve existing runs and their exact event histories. Use distinct deterministic random streams for synthetic mass, counter, depth, load, queue and telemetry. Represent ToF as a count and heartbeat as event-driven connectivity. Keep physical simulation and measurement processing separate.
- Prefer interpretable bounded fusion. Expose the standalone baselines, missingness, uncertainty and reliable empty reset. Preserve real eligibility checks when estimates drift. Numerical confidence and synthetic noise assumptions require calibration.
- Keep existing service ranking when current telemetry permits it. Use measured congestion to break simultaneous ordinary group ties. Fall back to eligible ID order during telemetry loss and suspend speculative movement at permitted landings. Sensor-enabled runs withhold the simulator boarding-size statistic from demand learning.
- Persist delivered observations through the existing archive. Use deterministic replay for in-flight packets. Record acquisition and delivery times separately.

## Phase 10 — advanced building categories

- Keep templates server-side. Persist expanded scenarios for replay and let the editor preview and modify the selected configuration before application. Include hotel and education from FEATURES.md section 6 alongside the five acceptance profiles.
- Use editable building-local windows and weighted purpose preferences. Keep residential replay compatible when new settings are absent. Model operating hours at whole-hour resolution and keep the existing 1,000-request guard.
- Keep medical urgency distinct from permissions. Reserve the hospital medical car for group-specific synthetic clinical calls and retain ordinary aging rules. Simulated staff status describes a party, while session authentication controls access to the application.
- Keep the predictor independent from generated labels and schedules. Match imported observations by category, name and floors. Use existing group dispatch, service access checks and adjustable parking objectives to express category preferences. The templates are illustrative, with no measured real-world calibration.

## Phase 11 — reproducible reports

Pair the same generated traffic across fresh policy instances. Preserve the first selected policy as reference. Compare withdrawal with a separate healthy trial of the final policy, keeping the input unchanged. Exclude wall-clock latency and Git metadata from deterministic replay checks. Reject incomplete drains. Retain reports in a separate owner-scoped table so replaying an experiment cannot change a running viewer. No new services or dependencies.

## Phase 12 — protected single-worker hosting

- Keep the live frontend and API on one origin. Use optional role logins backed by platform secrets and session-scoped archives. Production startup requires PostgreSQL, an exact HTTPS origin and administrator credentials. Access checks run before request validation. Local SQLite remains available.
- Use psycopg with a dedicated PostgreSQL session, an exclusive advisory lock and expected cursor updates. This preserves the existing simulation ownership model. Scaling to multiple writers requires a separate design review.
- Reserve mutation keys before dispatch. If a worker dies, require reconciliation for pending keys. Keep the command journal separate from the transaction that persists simulation state.
- The independent Astra 6.3 Medium review flagged competing writers, persistent-cookie stream access, missing model checkpoints, unbounded database waits and incomplete authorization. Added exclusive ownership, signed stream tickets, role checks, audit records, timeouts, and recovery tests. No new controller leakage or benchmark pairing issue was identified in that review.

## Shared-car correction

Keep legacy service as the default for documents without an engine field. Ship collective service behind explicit scenario selection and make dispatch and parking controls separate. Keep the same event contract and parent request IDs for split parties. The benchmark report adds portions only for shared-car runs. Store new experiments concurrently with legacy ones. Use subprocess isolation for benchmark computation while maintaining the existing API and database ownership rules.

## Forecast transfer study

- Give all candidates the same recorded minutes. Require four matching weekly blocks before using their mean. Otherwise count a fallback and use the existing rate forecast. Exclude targets with incomplete observation from every candidate.
- Keep candidate selection offline. The repeating office advantage reversed when the peak ended early. Interval coverage fell below target, so a validation winner alone is insufficient evidence for live parking. Require authorized building observations and a separate paired service comparison before reconsidering this decision.

## Field data readiness

- A simulation calendar and import timezone cannot establish actual recording times. Leave the study calendar and uptime blank on export. Convert verified intervals to UTC, merge them, and censor partial minutes. Reject unsupported sub-microsecond precision to avoid false coverage.
- Bind snapshots to archive versions and normalized CSV bytes to catch accidental mixing. These checksums do not authenticate the recorder. Verify against independent collection records. Keep incomplete plans visible in diagnostics without inspecting held-out scores. Use the original chronological protocol unchanged.

## Hosted checkpoint performance

Keep the single writer. Reduce database exchanges for clock-only writes without introducing asynchronous saves that could acknowledge an uncommitted control. A stale viewer must fail even if the event cursor matches when its saved time or active run differs. Keep device transfers limited to scenario JSON and verify archive isolation separately.

## Testing deployment recovery

Keep the recovery drill isolated from user databases and external hosts. Before starting the restored worker, disable connections to the source database in the temporary test cluster. Verify the connected database, TLS and writer lock, then resume service and check the new checkpoint. This prevents a worker silently using its original data from passing the recovery test. Same-cluster recovery does not establish disaster recovery across provider outages.

## Preserve assignment evidence when parties split

Capture the assignment when riders board. A later assignment can happen before those riders exit. Snapshotting only at exit loses attribution. Use a versioned report extension because replay compares report data exactly. Retain historical manifest defaults and keep trace verification offline to avoid changing dispatch inputs, event order or checkpoint bytes. The trade-off is extra report space and a temporary ledger proportional to requests and active portions.

## Demonstrate coordinated motion without a second simulation engine

Replace the single-trip Pages recording with a two-car trace from Viewer. Retain the original live reset fixture and the existing playback controls. The larger JSON download buys a reproducible intermediate pickup, opposite travel and independent stops without hosting an API or reimplementing dispatch in JavaScript. The recorded example cannot accept new hall calls.

## Reuse scenario validation for portable drafts

Fixed browser steps blocked valid decimal settings imported from the API. Keep unit steps on integers and permit fractional values within the schema bounds for continuous inputs. Native form validation covers mounted fields only. The editor also sends the full draft through the existing Scenario validator before download, catching hidden invalid values and conflicting time windows. This adds one same-origin request and requires a connected backend at export time.

## Reproduce observation snapshots by import version

Use the existing cumulative import ledger to reconstruct any previously accepted dataset prefix. Pin the same version in browser requests, downloads and study manifests. A fresh request without the parameter keeps the original latest-version behavior. This reuses the stored rows and requires no migration. Validate timestamp precision and preserve JSON key pairs through mapping so malformed records cannot silently change identities before conflict checks.

## Separate fleet configuration from measured dispatch outcomes

Keep established policy mappings so stored experiments remain reproducible. A label like nearest can imply both an assignment rule and one-party service. For new comparisons expose both dimensions and let the operator choose cabin service for group and parking policies without changing the live scenario. This makes matched parking experiments possible while retaining historical baselines. A difference in configuration alone cannot prove a difference in actual assignments.

## Retain the live forecaster after calibration stress testing

Validation on repeating schedules often selects weekly for longer horizons. A change in peak duration makes that choice unreliable. Keep selection offline and preserve the current controller readiness rules. Add optional synthetic calibration outages without changing the original four-condition protocol. Record the first partial offline minute atomically with the clock. Keep strict replay checks so an inconsistent historical checkpoint remains detectable.

## Keep collective service at the last landing as the reference

A small sample of moves at a shorter idle delay did not establish lower waits. Keep the existing timeouts and objective. Fail closed when a projected minute lacks readiness, uncertainty, or valid unique origin weights. Preserve support for partial origin distributions whose total probability is at most one within floating point tolerance. Record diagnostic categories separately from archived reason strings. Investigate any replacement for the uncertainty penalty on new development data before evaluating on fresh held-out scenarios.

## Recheck fault state when applying queued controls

Checking a command on submission catches ordinary operator errors. It cannot account for earlier diagnostics still queued for the same instant. Repeat the relevant fault check at execution and record cancellation or blocked restoration. Preserve the existing distinction between confirmed faults and routine inspection orders. Idle drains process due commands without advancing to unrelated future clock markers.

## Compare service outcomes on matched cohorts in benchmark v5

A rejected passenger cannot contribute a completed wait. Counting fewer long waits when more riders are rejected can reward worse service. Compare the same served count per request, including split parties, and report the number of eligible pairs. Retain old version behavior for saved replay. Separate waiting and riding at the cutoff to distinguish a pickup backlog from ongoing service. Keep the original research traffic, policy settings and evaluation window unchanged. The new analysis reuses previously seen inputs and supplies no new independent validation.

## Persist quiet completion and orderly shutdown

Keep event-based and periodic checkpoint batching during ordinary playback. A terminal transition is a durability boundary even without a passenger event. On clean shutdown, flush active sessions after the ticker stops. Keep the last observed cursor so restart agrees with existing replay semantics. Handle each failed write independently and retain the prior durable state for that session. This adds synchronous work during shutdown. The host must allow time for that work before forcing termination.

Retain a single writer and browser-scoped history. A second browser authenticated with the same role still requires its own session. Exercise that boundary and benchmark report recovery in the logical backup drill.

## Correction Phase 11 • field preflight

Reject duplicate object keys recursively before strict study validation. Different readers can select different values from an ambiguous manifest. Preserve direct scoring for existing studies and add an explicit report comparison for reviewed work. Repeating the bounded conversion costs a second parse but keeps the evaluator and the coverage logic unchanged. Even formatting changes to source files require a new review. A report is a reproducibility check, not proof of identity or authorization.

## Archive restart during field workflow checks

A PostgreSQL client can finish disconnecting before the server releases the advisory lock. Retry once after 50 ms only on lock contention. That delay succeeded in a local reproduction. It bounds the extra sleep and carries no guarantee on a remote host. Do not unlock another session or bypass the single-writer constraint.

## Correction Phase 12 • presentation

Generate portable HTML and PDF locally from the static build and documented synthetic results. The presentation owns no simulation state. Use the recorded 100 ms samples and server motion intervals for cabin positions. Keep generated files outside Git. Separate the five-seed office comparison from the longer study because the inputs and parking activation differ.

## Final audit • preserve time and paired evidence

An accepted configuration replacement closes the previous run at the request clock. Advance once before the existing save. The replacement starts at zero. During summary generation, require one healthy control per withdrawal seed using the final declared policy. Recompute the contrast against that same policy under withdrawal and reject a mismatch instead of silently rewriting the stored result.

## Deployment preparation • separate PostgreSQL recovery target

A second database in the source cluster shares its roles and server state. Exercise recovery with that cluster offline and a fresh cluster with a distinct system identifier, port and role password. Restore ownership by creating the unprivileged login before restoring the schema. Use an application-only passfile for the worker. Keep this a disposable loopback exercise. A provider recovery test needs an approved host.

## Recurring rush study • Phase 1

Keep the model and parking rule independently selectable. Unversioned settings retain demand-v1 and horizon-v1. Omit legacy version fields from serialized settings so old configuration hashes stay stable. The new options are learning.version = demand-v2 and parking.horizon_version = horizon-v2 with parking.policy = horizon. The model identifier appears in forecasts and checkpoints. Run recovery rebuilds the model from its original scenario and checks its saved parameters.

Use comparable five-minute slots, a 28-day default half-life and two consecutive comparable anomalies before reducing one slot's weight. Apply the Gamma–Poisson arrival probability in horizon-v2. Select the dispersion multiplier on synthetic probability validation only. The treatment of exposure, missing minutes and uncertainty is detailed in THEORY.md.

## Recurring rush study • Phase 2 fixture

Use a separate seeded generator for the twelve-week evaluation fixture. Its traffic is independent of simulator state. Retain one CSV in chronological order and define splits by half-open date ranges. Keep the building configuration separate so the same calls can be replayed with different policies. Use the calendar's assumed holidays as optional model features and hold the actual event schedules, jitter and shift out of features. Preserve ordinary demand version defaults in the office fixture so each evaluation declares its model explicitly.

## Offline rush forecasts

Freeze the fitted trees after training and validation. Refresh lag features and statistical histories with completed observations at each issue. Disable automatic early stopping to avoid a random validation partition. Score full three-bin forecasts within each split. This excludes the last two issue times at each boundary and keeps labels from crossing into the next split. Keep both the boosted and historical approaches available for later paired tests. A forecast ranking alone cannot select a parking policy.

## Median placement study

Keep the exhaustive solver in the headless simulator through a separate MedianParking option. The office study has 100 destination pairs before access filtering. Enumerating destinations scales exponentially with car count. Keep it outside the public scenario schema and leave previous policies, UI, replay and deployment defaults intact. The one-expected-call minimum per five-minute bin, five-second arrival margin and 120-second cooldown are study assumptions. They have not been tuned against either held-out week. Freeze them before paired testing. Selecting for shorter pickup distance may increase empty travel or fail to reduce actual wait.

## Held-out paired service study

Freeze docs/RUSH_PROTOCOL.md before scoring. Cluster comparisons at the seed level because passengers and repeated windows share fleet state and trained models. Average per-seed metrics, including p95, with equal seed weight. Include the normal and shifted weeks separately. The ten seeds quantify sensitivity to the synthetic generator's randomness. The repeated calendar and selected synthetic scenario are shared limitations.

During validation the 31-leaf candidate overflowed for seed 44. Reject any candidate with nonfinite or nonpositive validation means before computing Poisson deviance. Keep all finite positive predictions, including large errors. Stop if no valid candidate remains. No held-out wait metric selects a model, parking rule or seed. Expose this instability in the study limitations. Do not use the oracle for operational dispatch.

## Static comparison

Use synchronized SVG elevations for the default Pages comparison. This avoids duplicate WebGL scenes and keeps the original 3D viewer available separately. Preserve running mean wait and empty travel side by side. Keep model fitting in the build job and the shared clock in the browser. The short example restarts both fleets at the window boundary, so use the longer matched study for research claims. Verify the README table against scripts/rush_table.py and the committed study CSV.

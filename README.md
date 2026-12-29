# FloorCast

[Research presentation and speaker notes](docs/presentation/README.md)

[Open the GitHub Pages replay](https://voltrezzz.github.io/FloorCast/) · Press Play to watch the recorded fleet scenario. Building edits, new passenger requests and experiments require the Python backend.

A research project for simulating elevator traffic and evaluating building-specific dispatch policies. FloorCast simulates up to four independently moving elevators with manual, seeded automatic or hybrid demand. Compare group assignment, nearest eligible and directional dispatch, or run the original single-car FCFS fixture.

## Resume on any device

Open the Voltrezzz/FloorCast repository in GitHub Codespaces or select it in Codex Cloud. Use the **main** branch. Read [the handover](docs/HANDOVER.md) and check the latest commit and GitHub Actions results. Push authorized checkpoints before switching devices. A stopped workspace can lose unpushed changes if deleted.

Codespaces runs setup on creation. In Codex Cloud or a Linux shell with Python 3.12 including venv, Node 24, npm and Chrome or Chromium, run from the checkout root

```sh
bash scripts/setup.sh
bash scripts/check.sh
```

Setup installs pinned uv inside .tools and syncs .venv and node_modules from lockfiles. Playwright starts a local test server. On Linux without a system browser use `npx playwright install --with-deps chromium` after setup. The devcontainer runs this on creation. For intentional dependency updates use `.tools/bin/uv lock --cache-dir .tools/uv-cache` after editing pyproject.toml or `npm install --package-lock-only --cache .tools/npm-cache` after editing package.json. Re-run both scripts and commit matching locks.

## Open the dashboard

After the checks have built dist, start the single-worker server in the checkout root.

```sh
.venv/bin/python -m uvicorn floorcast.api:app --port 8100
```

Open http://127.0.0.1:8100 or privately forward port 8100 in Codespaces. For frontend development run `npm run dev` in another terminal and use Vite's address. Vite proxies API calls and WebSockets to port 8100. Rebuild with `npm run build` before using the bundled UI again.

Press Play to run the initial trip. Pause freezes virtual time. Auto orbit controls just the camera. Drag to rotate, right-drag to pan, scroll to zoom, or select front elevation, isometric or reset. Settings controls orbit speed and reduced motion. Use 2D on slower devices. Click a floor to see its counts and preselect a pickup. Add request queues a rider or party. Press Play after adding to a stopped run. Reset clears this browser session's run and restores the initial trip.

### Configure a run

Open **Building and demand** in the header. Add basement or upper floors, edit purposes and estimated occupancy, and set floor height, cabin capacity and movement timing. Apply the changes to replace the active run with a paused run. Export JSON to keep a copy or import it to start the same scenario in another workspace.

- **Manual** starts with one standard trip and accepts additional requests.
- **Automatic** generates all arrivals from the seed, floor populations, local start time, demand window and trip rate.
- **Hybrid** accepts manual calls alongside the seeded arrivals. A group must fit in the cabin.

In automatic and hybrid modes the clock runs through the demand window and finishes any trips still queued. Reset replays the current configuration and seed. Manual calls can be added again as needed. The editor supports one to four cabins and 2–20 consecutive levels including ground floor 0.

On the live dashboard, use **Building and demand → Export JSON** to check the draft schema and save a configuration up to 32 KiB. **Import JSON and restart** applies it in another session. Starting the run enforces the 1,000-request limit. To transfer a building with session-specific historical origins, clear the history selection in the draft before exporting and select the appropriate dataset on the receiving device.

For an authorized seven-week observation study, use **Data archive → Imported datasets → Study ZIP · all rows**. The [field recording guide](docs/FIELD_STUDY.md) includes blank templates, an offline coverage check and instructions for verifying the reviewed inputs before scoring.

Each browser session has its own archive. Tabs sharing a cookie share controls, and a backend restart restores the last saved run paused when the browser keeps that cookie. Reset starts a new archived run. The server uses one local SQLite file at `.floorcast/archive.sqlite3` by default. Set `FLOORCAST_DATABASE` to use a different file. Keep a backup or export datasets before disposing of the workspace.

### Try fleet dispatch

1. Open **Building and demand → Elevator fleet**. Choose two configurable elevators and **Group assignment**. Give E2 three seats and start it on L2. Apply the configuration in manual mode.
2. The standard trip occupies E1. Add a request for three passengers at L0 going to L1. Press Play. E2 moves to pick them up while E1 serves its own trip. Select E2 to inspect its occupancy and target. Switch to 2D to see the two shafts side by side.
3. To test restricted access, mark L1 staff-only and start a new run. Compare an urgent passenger request to L1 with a staff request. Only staff can use that floor. Service group and rider permissions are independent. A valid call that no car can serve appears under **Unserved calls**.
4. For a paired comparison run `.venv/bin/python -m scripts.compare_dispatch`. See [measured results](docs/EXPERIMENTS.md) and [policy rules](docs/THEORY.md#phase-5-dispatch-rules).

The interactive controls require the Python server. The GitHub Pages build plays a recorded two-car simulation with five passengers and an intermediate pickup. It has no live control or archive API.

### Watch demand learning

Open **Building and demand** and choose automatic or hybrid mode. Under **Demand learning**, select **Pure** to learn from observations alone or **Building category prior** to start with adjustable assumptions. Apply the scenario, select 60× playback and press Play. In **Demand forecast**, watch pickup probabilities change with arriving calls. Expand **Model evidence** for uncertainty, monitored minutes, boarding samples and prediction errors.

A dash means the estimate is unavailable. A quiet monitored minute contributes zero calls. Manual mode tracks origins without assuming that the time spent serving trips measures demand. A ready forecast can guide idle parking. The selected dispatcher retains control of passenger service.

To reuse an import, choose **Historical origins** and set the building time zone. Only pickup locations before the run start from the selected version and matching building are included. Reset restarts learning from the same settings and history. Download **Forecast JSON** for a saved run from **Data archive**. Back up a retained SQLite archive before upgrading to schema version 3.

Run `.venv/bin/python -m scripts.compare_forecasts` for the chronological baseline comparison. See [evaluation](docs/EXPERIMENTS.md#phase-6-walk-forward-forecasts) and [the model equations](docs/THEORY.md#phase-6-forecast-mathematics).

Run `.venv/bin/python -m scripts.calibrate --stress` to compare 1-, 5- and 15-minute forecasts over seven synthetic weeks with schedule shifts and recording outages. See [forecast reliability](docs/EXPERIMENTS.md#correction-phase-6--forecast-reliability-during-outages).

### Try idle parking

Run `.venv/bin/python -m scripts.audit_parking > parking-audit.json` for matched shared-car decisions, wait and fairness results. See [why parking rarely activates](docs/EXPERIMENTS.md#correction-phase-7--why-parking-rarely-activates).

In **Building and demand → Idle parking**, choose **Return to lobby**. Leave the manual fixture and 180-second delay unchanged. Apply and play at 60×. The rider finishes at 00:00:10, the empty cabin starts down at 00:03:10 and parks at L0 at 00:03:14. Select the cabin for its next check and parking target. A passenger assignment cancels the countdown. An empty car already moving can take a call at its next permitted landing.

For a predictive run, choose **Automatic** demand, 45 minutes, seed 17, 0.6 trips per person-hour, two cars starting at L0 and **Predictive · adaptive delay**. Use five floors with 120 occupants on L4 and zero elsewhere. Keep other defaults. The first parking move starts near 00:13:39. Inspect **Data archive → Simulation runs → Event origin → Parking** for the costs, demand estimate and decisions. The screen's empty travel total already includes parking travel.

The default **Stay at last landing** preserves existing runs. Fixed-delay and adaptive policies wait for a ready forecast. The immediate experimental policy removes the initial delay while retaining the evidence, cost and cooldown checks. Manual mode lacks monitored minutes, so predictive policies hold. Use `.venv/bin/python -m scripts.compare_parking` for the [paired results](docs/EXPERIMENTS.md#phase-7-paired-parking-runs). See [the decision rule](docs/THEORY.md#phase-7-predictive-parking).

### Simulate maintenance

Let the manual fixture finish, then open **Maintenance** in the header. Select E1, enter a reason and choose **Withdraw elevator**. The car goes offline once the cabin is empty at a closed landing. **Restore elevator** returns it to service. Enter a start or end as an absolute simulated second to schedule the work. Press Play to advance to a scheduled time.

Under **Simulated diagnostics**, submit the suggested heartbeat age of 6000 ms. The resulting alert leaves the car eligible for service. Choose **Confirm fault and withdraw** to open a maintenance order. Submit a healthy reading such as 100 ms, then restore service. The panel shows recent transitions and active alerts. Export the full history from **Data archive → Simulation runs → Event origin → Maintenance**.

In automatic or hybrid mode, **Simulate feed outage** marks the building's observation feed unavailable. The simulator continues recording and serving calls. The predictor excludes incomplete minutes and shows the coverage gap in **Model evidence**. Back up any retained SQLite archive before schema v4 opens it. See [maintenance controls and event schema](docs/DATA_SCHEMA.md#phase-8-maintenance-inputs).

### Inspect and import data

Open **Data archive** in the header. **Simulation runs** shows observed events, supports floor and origin filters, and exports the event trace and its scenario revision. **Imported datasets** shows source versions, normalized rows, and import history, with CSV, JSON and Excel exports. Use **Through version** to review and download all batches up to a selected import. Archive a dataset before replacing observations for the same source. Archived rows remain available.

Give each source record a stable event ID. Upload CSV, JSON objects, or the first worksheet of an Excel `.xlsx` file. For example, a CSV row can use these headers and values.

```csv
event_id,timestamp,origin,direction,passenger_count
call-241,2026-01-05T08:00:00+05:30,0,up,2
```

Preview first. Supply an IANA timezone such as `Asia/Kolkata` if the file contains local times without an offset. Supply an origin and direction or a known destination. Unknown passenger counts stay blank. Check rejected rows before importing. Exact duplicates are skipped and conflicting IDs require correction. See [dataset and API contracts](docs/DATA_SCHEMA.md#phase-4-datasets).

## Run the residential fixture

From the checkout root after setup, run

```sh
.venv/bin/python - <<'PYTHON'
from floorcast.simulation import Simulation

sim = Simulation()
sim.request("r1", 0, 2)
for event in sim.advance(10_000):
    print(event.time_ms, event.kind, event.car.floor, event.car.occupancy)
PYTHON
```

Expect boarding at 1000 ms, exit at 8000 ms and idle at floor 2 at 10000 ms. Floors are 0–2 and the car carries one passenger. While moving, floor is the last landing and target is the next one. See [the simulator interface](docs/ARCHITECTURE.md#phase-1-interface) and [executable scenarios](tests/test_simulation.py).

## Project guide

- [Implementation and acceptance](docs/IMPLEMENTATION_PLAN.md) · [Roadmap](docs/ROADMAP.md) · [Product requirements](docs/FEATURES.md)
- [Architecture](docs/ARCHITECTURE.md) · [Event contracts](docs/DATA_SCHEMA.md) · [Theory](docs/THEORY.md)
- [Experiment protocol](docs/EXPERIMENTS.md) · [Cloud operations and cost](docs/CLOUD.md)
- [Decisions](docs/DECISIONS.md) · [Progress and learning](docs/PROGRESS.md) · [Agent instructions](AGENTS.md)

### Try virtual sensors

In **Building and demand → Virtual sensors**, enable the instruments. Set missed, false and reversed detection probabilities to zero for a clean counter. Apply and play the manual fixture at 1×. Watch entries, exits, depth, load and the fused estimate for E1. The floor list shows the most recent observed queue. A dash means there is no usable reading. Simulated riders and waiting totals provide an evaluation reference.

Try 90 kg of cargo or disable the depth and load channels. For a link outage submit a cabin sensor link value of 0 under **Maintenance**, then 1 to reconnect. In **Data archive**, filter simulation runs by **Sensor** to see delivered observations. Run `.venv/bin/python -m scripts.compare_sensors` for the [paired comparison](docs/EXPERIMENTS.md#phase-9-occupancy-estimates). See [the measurement assumptions](docs/THEORY.md#phase-9-sensor-fusion).

Run `.venv/bin/python -m scripts.audit_sensors` for [shared-car measurements under delayed delivery and channel loss](docs/EXPERIMENTS.md#correction-phase-8--delayed-shared-car-observations).

### Run a building preset

Open **Building and demand**, select a **Building preset** and choose **Load preset**. This replaces the draft. Edit the building, elevator permissions and traffic schedule, then choose **Apply and start new run**. The **Category** field changes the category of your current draft. Load a preset to replace its floors, fleet, schedule, learning and parking settings together.

Try **Hospital** at 60×. E1 handles public traffic, E2 serves staff and E3 carries medical parties. L4 is restricted. To verify access, add an urgent passenger request from L0 to L4, then repeat with Staff and the medical group. The first becomes unserved. Only the authorized party reaches L4.

Try **Office** at 08:00 and 12:00 or **Shopping mall** on a weekday and a weekend. Edit the hourly multipliers and preferred purposes to study changes in flow. See [profile assumptions](docs/THEORY.md#phase-10-traffic-profiles) and [seeded checks](docs/EXPERIMENTS.md#phase-10-preset-checks).

## Compare policies

Run `.venv/bin/python -m scripts.validate_research ../research-results --metrics-v5` to reproduce [the five-scenario benchmark audit](docs/EXPERIMENTS.md#correction-phase-9--paired-benchmark-audit). Add `--study steady` for one scenario. New reports separate people waiting at cutoff from those aboard. Check the number of matched seed pairs before interpreting wait differences.

On the live dashboard, choose **Telemetry → Benchmarks**. Choose a preset or the current fresh automatic/hybrid configuration. Select policies in baseline-first order. Each run starts from the scenario's initial conditions, independently of playback. Select a row to see calls, routes, assignment explanations, forecast errors and parking decisions. Export the report before switching devices. Use **Replay manifest** to compare the saved deterministic results with a new run.

To isolate parking, choose **Shared cabin** under **Group and parking cabin service** and compare collective against a parking policy. Check for **Changed · parking**. If the engine also changes, cabin sharing may explain the difference. This selector affects the study only.

For a portable study, run from the project root

```sh
.venv/bin/python -m floorcast.benchmarks --preset hospital > hospital.json
.venv/bin/python -m floorcast.benchmarks --manifest hospital.json > replay.json
```

The second command accepts a report downloaded from the dashboard or its manifest alone. Compare runs and paired differences separately from host timing. See [experiment results](docs/EXPERIMENTS.md) and [metric definitions](docs/THEORY.md). GitHub Pages remains a recorded replay. The live API and its session history require the Python backend.

## Verify hosted operation locally

The default SQLite server is for private local development. Keep it bound to loopback. For the PostgreSQL checks set `FLOORCAST_TEST_POSTGRES` to a dedicated, disposable PostgreSQL 16 database using the environment secret store. These tests create tables and test records. Never use a production database for them.

```sh
bash scripts/setup.sh
bash scripts/check.sh
bash scripts/check-hosted.sh
bash scripts/build-pages.sh
npx playwright test -c playwright.pages.config.ts
```

Without the test URL pytest skips the PostgreSQL-specific cases. The hosted smoke test uses OpenSSL, curl and a temporary loopback HTTPS server. See [cloud operations](docs/CLOUD.md) for the required secrets, supported account roles, recovery checks and release gates.

For a local backup drill with two browser sessions, a saved experiment and PostgreSQL TLS, follow the [staging prerequisites](docs/CLOUD.md#rehearse-a-backup-restore-behind-a-proxy) and run `bash scripts/check-staging.sh`. The drill stops the source cluster, restores a fresh PostgreSQL cluster and resumes two occupied cars. It requires no provider account.

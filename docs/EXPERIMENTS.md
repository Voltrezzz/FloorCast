# Evaluation protocol

The contract fixtures test formats only. See the Phase 5 comparison below for the first synthetic dispatch measurements.

1. Save a manifest with Git revision, lock versions, building and demand versions, independent demand/sensor/policy seeds, virtual horizon, warm-up, model cutoff, policy parameters and metric definitions.
2. Split chronologically into training, validation and final test. Hold out independent traffic scenarios including shifts, congestion, maintenance and sensor loss. Fit transformations on training data. Use only observations available by each decision time. Freeze tuning before the test. Log any online updates after prediction.
3. Replay identical exogenous arrivals across FCFS, nearest eligible, collective, SCAN/LOOK variants, fixed lobby, last-floor and adaptive policies. Separate parking and dispatch effects. Simulated measurements may differ by policy. Never train on predicted labels.
4. Report paired differences across independent seeds with uncertainty intervals over runs. Record mean and p95 wait, ride and total, unfinished queue and censoring, throughput per simulated hour, worst group wait, empty travel, stops, availability and violations. Label uncalibrated energy as a proxy. Score count forecasts with MAE and floor probabilities with log loss. Report failures and baseline wins.
5. Archive raw references, parameters and results together. Re-run a manifest and compare canonical event streams and metrics before reporting.

## Phase 5 paired dispatch check

Run `.venv/bin/python -m scripts.compare_dispatch` at the Phase 5 implementation commit. The script generates each seed once and replays the same arrivals on three fresh runs. Seven floors, 32 residents per upper floor, Monday 2026-01-05 at 08:00, 15 minutes of demand, 1.5 trips per person-hour before profile adjustment, one rider per call. E1 starts at 0 with 2 s per floor and E2 at 6 with 1.2 s per floor. Both seat one. No warm-up, restrictions, learned features or parking. Drain each queue with a 24-hour safety limit and assert every arrival exits. Wait runs from arrival to boarding. Empty travel counts floor intervals to pickups.

| Seed | Policy | Exits | Mean wait (s) | Max wait (s) | Empty floors |
|---|---|---:|---:|---:|---:|
| 17 | Group | 114 | 12.34 | 38.57 | 236 |
| 17 | Nearest | 114 | 12.43 | 38.57 | 236 |
| 17 | Directional | 114 | 10.65 | 49.82 | 208 |
| 42 | Group | 113 | 12.51 | 40.68 | 229 |
| 42 | Nearest | 113 | 13.36 | 40.68 | 235 |
| 42 | Directional | 113 | 12.26 | 69.44 | 215 |
| 93 | Group | 120 | 26.62 | 62.25 | 268 |
| 93 | Nearest | 120 | 26.73 | 62.25 | 272 |
| 93 | Directional | 120 | 16.64 | 71.56 | 200 |

All three policies finished 347 trips each with zero unserved calls. Directional had shorter mean waits and less empty travel on every seed. Group and nearest tied for shortest maximum wait on each seed. These three synthetic runs describe one scenario and provide no statistical or real-world guarantee. Broader evaluation and uncertainty intervals belong to Phase 11.

## Phase 6 walk-forward forecasts

Reproduce the JSON report with `.venv/bin/python -m scripts.compare_forecasts` at the Phase 6 implementation commit, using the repository locks. The same report was reproduced twice. This is a synthetic forecast comparison. There are no parking actions or claims about waiting times.

Three paired replicates start on Monday 2026-01-05 at 07:00 with seeds 101, 211 and 307. Each replicate concatenates three independent 60-minute residential traces with offsets 0, 1 and 2 added to its seed. Generate one-person calls, seven levels, 40 initial residents each on L1–L3 and a base intensity of one trip per person-hour. Each hour starts from the specified population. The shifted test moves the 120 residents to L4–L6 and raises the base intensity to 1.8 for the third hour only. The models retain the original building assumptions. They receive only elapsed time and the call-origin histogram after each minute is scored.

- Train online in hour one and report the cold first ten minutes separately. Validate in hour two. Evaluate in hour three. Keep all settings fixed, with no tuning on the final hour. After each prediction and score, incorporate that minute for future predictions. The two scenarios share the first two hours.
- Pure and prior use the same adaptive model with a 30-minute half-life. Prior adds three equivalent calls and an assumed 30 calls/hour. Expanding uses all past minutes equally. Recent uses the last five. Both baselines smooth floor shares by 0.5 per floor. For a common scoring denominator, missing predictions use zero calls or uniform floor probabilities in this experiment only.
- Report unweighted means of per-replicate scores. Count MAE is in calls per minute, origin log loss is in nats per call, and calibration error is the absolute gap by top-floor confidence bin weighted by call frequency. Lower values are better for all three. See THEORY.md and tests/test_learning.py.

| Period | Model | Count MAE | Origin log loss | Calibration error |
|---|---|---:|---:|---:|
| First 10 minutes | Pure | 1.784 | 1.434 | 0.085 |
| First 10 minutes | Prior | 1.962 | 1.264 | 0.119 |
| First 10 minutes | Expanding | 1.783 | 1.432 | 0.115 |
| First 10 minutes | Recent | 1.781 | 1.436 | 0.114 |
| Validation | Pure | 1.460 | 1.344 | 0.069 |
| Validation | Prior | 1.521 | 1.319 | 0.079 |
| Validation | Expanding | 1.437 | 1.284 | 0.044 |
| Validation | Recent | 1.526 | 1.432 | 0.085 |
| Stable test | Pure | 1.459 | 1.357 | 0.071 |
| Stable test | Prior | 1.571 | 1.340 | 0.079 |
| Stable test | Expanding | 1.385 | 1.293 | 0.022 |
| Stable test | Recent | 1.461 | 1.462 | 0.113 |
| Shifted test | Pure | 2.015 | 1.475 | 0.056 |
| Shifted test | Prior | 2.322 | 1.513 | 0.072 |
| Shifted test | Expanding | 2.606 | 2.618 | 0.229 |
| Shifted test | Recent | 2.164 | 1.545 | 0.087 |

The prior improved early origin log loss while increasing count error. The expanding average won all three metrics on stable test traffic. The pure adaptive model won all three on shifted test traffic. Three seeds and a single type of artificial disruption cannot establish general superiority, calibrated real-world confidence or the benefit of any one component in isolation.

## Phase 7 paired parking runs

Run `.venv/bin/python -m scripts.compare_parking` on the Phase 7 implementation for 30 JSON rows. Repeated invocations produced identical bytes. Each of five policies saw identical timestamps, origins, destinations and counts within each profile and seed. The script verifies those private fields only after playback and checks that all passengers exited. Every policy used the same group dispatcher, two one-seat cars starting at L0, 2 s per floor, 1 s per door stage, pure cold start, 180 s base delay, 120 s cooldown and default margins. The immediate comparison removes only the observation delay.

The synthetic residential profiles have five levels and 120 people. Concentrated starts everyone on L4. Distributed starts 30 on each upper floor. Run 45 minutes from Monday 2026-01-05 at 08:00 with 0.6 trips/person-hour before profile adjustment and seeds 17, 42 and 91. Include warm-up. Drain outstanding work with a one-hour safety limit. Each policy served 252 passengers per profile across all three seeds with zero unserved. Means and p95s below are unweighted averages of the three run statistics, in seconds from arrival to boarding. Travel and moves are sums across seeds. Parking floors are included in empty floors.

| Profile | Policy | Mean wait (s) | Mean of p95s (s) | Empty floors | Parking moves | Parking floors |
|---|---|---:|---:|---:|---:|---:|
| Concentrated | Last | 8.208 | 16.977 | 776 | 0 | 0 |
| Concentrated | Lobby | 8.208 | 16.977 | 776 | 0 | 0 |
| Concentrated | Immediate | 5.674 | 13.936 | 788 | 80 | 299 |
| Concentrated | Fixed | 8.139 | 16.977 | 776 | 2 | 8 |
| Concentrated | Adaptive | 7.724 | 16.977 | 788 | 18 | 72 |
| Distributed | Last | 3.606 | 7.705 | 305 | 0 | 0 |
| Distributed | Lobby | 3.606 | 7.705 | 313 | 2 | 8 |
| Distributed | Immediate | 3.373 | 7.667 | 319 | 25 | 43 |
| Distributed | Fixed | 3.558 | 7.705 | 305 | 3 | 6 |
| Distributed | Adaptive | 3.550 | 7.705 | 309 | 6 | 11 |

Immediate prediction had the shortest observed waits and made the most moves. Fixed delay preserved the last-floor baseline's total empty travel. Adaptive saved 0.484 s of mean wait with concentrated demand and 0.056 s with distributed demand relative to last-floor parking, adding 12 and 4 empty floor intervals respectively. Adaptive left the mean p95 unchanged in both profiles. For distributed seed 91, fixed had the shorter mean wait (3.491 s versus 3.539 s adaptive). Lobby return added travel without a wait reduction on the distributed profile.

For each profile take the three paired differences of mean wait (adaptive minus last). An illustrative 95% Student t interval uses the mean difference plus or minus 4.303 times the sample standard deviation divided by √3 (two degrees of freedom). This gives [−0.723, −0.244] s concentrated and [−0.148, 0.036] s distributed. Three seeds give little information about the distribution of differences, and these two profiles share a generator. Treat the intervals as exploratory. These runs establish neither a universal winner nor real-world energy savings. Broader held-out evaluation belongs to Phase 11.

## Phase 9 occupancy estimates

Reproduce with `.venv/bin/python -m scripts.compare_sensors`. Seeds 17, 42 and 91 each generate 200 independent parties uniformly sized from 1 to 8. An eight-seat cabin boards one party, then empties. Compare all three estimators against the actual rider count after each transfer. Replay each sequence with 0 and 90 kg cargo per party using default noise and no dropouts. Ground truth enters measurement generation and scoring only. All estimators use the same readings. The counter baseline carries drift across transfers. Hybrid adds depth and an empty-cabin reset. Errors below are mean absolute errors in riders over 1,200 samples per row.

| Cargo kg | Counter | Weight | Hybrid |
|---|---:|---:|---:|
| 0 | 0.9583 | 0.0967 | 0.0867 |
| 90 | 0.9583 | 0.4933 | 0.0592 |

With zero cargo, weight alone won for seeds 17 and 91. For seed 42 hybrid averaged 0.065 versus 0.1225 for weight. With cargo, hybrid had the lowest error on each seed. The alternating empty stops favor reconciliation. The experiment combines extra sensors with filtering and cannot isolate their individual effects. These results describe synthetic counts and provide no estimate of dispatch wait savings.

## Phase 10 preset checks

For each category, configure a fresh Viewer with the unedited preset, advance to 3,600,000 ms to allow drain and count actual arrivals, boarded passengers and unserved calls. All presets use seed 42, a 30-minute hybrid demand window, 0.6 trips per person-hour before schedule adjustment and parties up to three. Mall starts Saturday at 14:00 and the others Monday at 08:00. Each run completed before the drain limit. See tests/test_profiles.py.

| Preset | Calls | Passengers served | Unserved calls |
|---|---:|---:|---:|
| Residential | 84 | 166 | 0 |
| Hospital | 134 | 267 | 0 |
| Office | 212 | 427 | 0 |
| Mall | 200 | 404 | 0 |
| Hotel | 91 | 177 | 0 |
| Education | 131 | 261 | 0 |
| Custom | 30 | 68 | 0 |

Hospital E1 served 72 calls, E2 served 37 and E3 served 25, including 11 urgent calls. Taking E3 offline preserved the generated requests and produced 25 unserved medical calls. A separate test denies urgent public access to L4. These checks measure routing and conservation under synthetic assumptions. The different populations and calendars preclude ranking these buildings by performance.

## Phase 11 paired study at 3ce665b

Six synthetic studies, each with demand seeds 101, 202, 303, 404, 505. Each uses the preset 30 minutes, first five training, next five validation, remaining twenty for testing. No tuning during evaluation. Sensor seed 17 where enabled. All 145 trials including healthy controls reproduced exactly after JSON manifest reload, including event hashes, calls and metrics. Host timing is diagnostic only. These results do not establish performance on real buildings.

The main three studies use ordered policies group, nearest, directional, lobby, immediate, fixed, adaptive. The first three hold the last floor and change dispatch. Remaining policies use group dispatch and vary parking. Group is the baseline. The legacy single-car FCFS fixture and full collective/SCAN variants are outside this fleet comparison. Directional is a sweep heuristic. Each cell below averages five per-seed passenger mean waits in seconds. Intervals cover the paired difference in milliseconds.

| Preset | Group | Nearest | Directional | Lobby | Immediate | Fixed | Adaptive | Adaptive − group, 95% CI (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Hospital | 6.820 | 6.820 | 6.713 | 6.867 | 6.782 | 6.820 | 6.820 | 0 [0, 0] |
| Office | 9.233 | 9.841 | 9.411 | 9.280 | 9.068 | 9.211 | 9.194 | −38.9 [−114.6, 36.8] |
| Residential | 6.150 | 6.187 | 6.866 | 6.180 | 5.788 | 6.150 | 6.092 | −58.4 [−126.3, 9.5] |

No rejected parties in these three studies. Hospital directional dispatch had a lower point estimate than adaptive, with a paired difference against group of −107 ms [−495, 281]. Residential immediate parking produced the shortest average wait and increased empty travel from 106.8 to 115 floors. No evidence of a consistent adaptive advantage across these conditions.

- **Sensitivity** Residential with parking.idle_seconds 60 and policies group, fixed, adaptive. Adaptive minus group was −53.4 ms [−92.7, −14.0] and +1 empty floor. This exploratory contrast reuses seeds and does not justify changing the 180 s default.
- **Maintenance** Hospital with group and adaptive, E1 withdrawn from 600000 to 1200000 ms, reason "Benchmark service". Against healthy adaptive service, unserved people increased by 45.6 [37.5, 53.7]. All five seeds had different served sets. The lower raw served wait of 6.432 s cannot support a service improvement claim.
- **Sensor loss** Office with sensors.outage 0.1 and policies adaptive, congestion. Selecting congestion enables sensors on both sides and enables observed queue tie-breaking only for congestion. Both means were 9.491 s. Mean run counting MAE was 0.049 riders over available samples. Simultaneous calls are rare here.

To reproduce, extract each JSON report and run `.venv/bin/python -m floorcast.benchmarks --manifest hospital.json > repeat.json`. To regenerate without the artifact, use the settings above with floorcast.profiles.preset, floorcast.benchmarks.Manifest and report. See THEORY.md for drain, weighting and exclusion rules.

## Shared-car correction study

Run `.venv/bin/python -m scripts.validate_research OUTPUT_DIR` at the research checkpoint. Run `.venv/bin/python -m scripts.validate_horizons` for the separate count-forecast comparison. Reports include the expanded manifest, seeds, code revision, locks, trace hashes, per-passenger portion metrics and paired intervals. Each policy saw the same generated trips per seed. Four scenario families were frozen at 9abbe43 before running. A separate, slower one-car congestion exercise was fixed at 35cea63 before its own run. The study ran 800 policy trials and 20 additional healthy withdrawal controls. Each used 30 minutes of warm-up and six test hours. There are 20 independent seeds within each scenario. The first four scenarios reuse the same seed identifiers, so their results are reported separately. The congestion seeds are distinct.

| Synthetic scenario | FIFO mean wait (s) | Collective mean wait (s) | Collective p95 (s) | Collective minus FIFO, paired 95% CI (s) | Collective completions/h during window | Collective empty floors |
|---|---:|---:|---:|---:|---:|---:|
| Steady | 5.930 | 4.514 | 11.013 | −1.415 [−1.512, −1.318] | 96.94 | 500.30 |
| Peak | 7.397 | 5.666 | 14.345 | −1.731 [−1.919, −1.544] | 164.29 | 952.95 |
| Irregular pulses | 6.476 | 5.011 | 12.623 | −1.465 [−1.585, −1.344] | 123.00 | 684.85 |
| Withdrawal | 6.881 | 5.451 | 13.796 | −1.430 [−1.575, −1.285] | 141.84 | 830.55 |
| Congestion | 2010.342 | 2000.336 | 4064.445 | −10.006 [−17.083, −2.929] | 147.91 | 1230.65 |

FIFO and nearest share the legacy single-party cabin behavior. Collective, LOOK, and SCAN share cabins but differ in pickup selection and whether a sweep extends to its terminal. FIFO versus collective therefore changes both dispatch and shared-car service. Nearest follows FIFO arrival order and selects the nearest eligible free car. The collective parking arms share group assignment and isolate parking policy. The peak and irregular profiles use similar hourly windows with different pulse amplitudes. The withdrawal test models service removal and restoration. It does not represent detailed mechanical failures.

All five studies had zero terminal unserved passengers after drain. In the congestion case collective left 90.5 people unresolved on average at the cutoff and 900.45 served people waited at least 60 seconds. FIFO left 90.9 unresolved with 905.25 waiting at least 60 seconds. Reports include both fixed-window throughput and the legacy drain-normalized throughput. Per-seed p95 values are averaged in the table, and intervals use paired differences by seed. The intervals are exploratory across multiple outcomes. The energy index measures empty and loaded floor travel plus a nominal stop cost. It has no electrical calibration.

The 100 multi-horizon runs made zero parking moves and matched the corresponding collective runs on the reported wait and travel metrics. Adaptive parking made 29 moves across the five studies. No measured advantage can be attributed to the new parking policy. The current score subtracts one predictive count standard deviation and origin uncertainty, which can yield zero conservative demand at low call rates. No margins were changed after inspecting the held-out results.

The offline count exercise selected models by validation MAE on five distinct seeds per scenario. It evaluated 1, 5, and 15-minute cumulative pickup counts using held-out seeds, predicting before observing each minute. The weekly baseline uses four independent synthetic weeks preceding the test day. FloorCast and EWMA start with the evaluation day's warm-up. The weekly baseline had lower held-out 15-minute MAE than the other two candidates in all five families. Its stronger access to prior data and the synthetic repeating schedules limit generalization. The selected models are recorded in the report, with MAE, RMSE and signed bias. The live controller still uses the existing forecaster and does not automatically switch models. Calibration on observed building data is pending.

All 145 legacy trials reproduced canonical runs and comparisons after the engine change. One seed from each new family was replayed against the archived run and healthy control data after the forecast readiness fix.

## Forecast calibration and transfer protocol v1

Freeze this design before seeing outcomes. Score hall calls (one per party), never riders. Give all models the same seven Monday windows, 08:00–12:00 local, starting 2026-01-05. Weeks 1–4 supply history, 5 selects the lowest MAE separately by horizon, 6 estimates residual radii, 7 tests. Use non-overlapping 1, 5 and 15 minute blocks per horizon, predicting before observing the block. Allow causal updates after each observed minute in every split. Require all four previous matching weekly blocks for the weekly mean. Otherwise fall back to FloorCast. Compare to DemandModel rates and an EWMA of observed minute counts with weight 0.15, initialized at the first observation. Carry estimates between windows. Prefer FloorCast, weekly, EWMA in that order on ties. Report fallback and missing exposure. Exclude incompletely observed targets for all models.

Use absolute residual order statistic ceil(0.90 × (n + 1)) on calibration blocks, abstaining when the rank exceeds n. Report test coverage and width for continuous intervals truncated below at zero, alongside MAE, RMSE and signed forecast minus actual. Dependence and drift preclude a distribution-free coverage promise. Report paired 95% Student intervals over 20 seed-level MAE differences to FloorCast. Treat each family separately.

Use office, hospital, office with a peak ending one hour earlier only in week 7, and office with minutes [60,120) missing in week 4. Set trips per person-hour to 0.14 before profile multipliers. Use seeds 73101–73120 plus 1000 times the zero-based week index. Reuse seeds across conditions for controlled perturbations. No live policy changes based on synthetic performance. An authorized, complete observation export and independent coverage records are required for a building-specific assessment.

### Calibration results at e3a84de

Protocol commit d57abf6 preceded the first study run. Run `.venv/bin/python -m scripts.calibrate > calibration.json` outside the tracked tree or redirect into an ignored directory. Two runs at e3a84de produced identical JSON, SHA-256 `87f357dae187fd113a06739a4b6026911c3e40d71b2e364f63a1be23d1770372`. Later commits change the revision field. Compare the conditions object and lock hashes for numerical replay. The report includes input window hashes, scenario templates, per-seed selection, fallback counts, error measures, empirical coverage and widths. Each trial starts fresh. The forecast sees only counts and observation coverage after each minute closes. The pilot uses DemandModel point estimates regardless of live dispatch readiness. There is no simulated dispatch in this study.

Each row averages 20 seeds. MAE is in calls per 15-minute block. The last three columns refer to the rolling weekly candidate including fallback. A negative paired difference favors that candidate.

| Synthetic windows | FloorCast MAE | Weekly MAE | EWMA MAE | Validation pick MAE | Weekly minus FloorCast, 95% CI | Coverage | Mean width |
|---|---:|---:|---:|---:|---:|---:|---:|
| Office | 5.172 | 3.775 | 5.762 | 3.775 | −1.397 [−1.768, −1.026] | 93.1% | 18.60 |
| Hospital | 3.105 | 2.670 | 3.918 | 2.735 | −0.435 [−0.735, −0.135] | 92.5% | 13.60 |
| Office peak ends at 09:00 in test | 5.126 | 8.067 | 5.986 | 8.067 | +2.941 [2.556, 3.326] | 70.9% | 18.60 |
| Office history gap | 5.172 | 3.723 | 5.762 | 3.723 | −1.449 [−1.737, −1.161] | 94.4% | 21.78 |

Weekly won 15-minute validation in 20/20 office, 16/20 hospital, 20/20 shifted and 20/20 gap trials. An unannounced shift defeated selection even with a separate calibration week. Weekly overpredicted by 5.261 calls on average during the shifted test. FloorCast coverage there was 94.1% with wider intervals averaging 28.79 calls. At one minute FloorCast had lower mean MAE than weekly in every condition. At five minutes weekly minus FloorCast was −0.052 [−0.146, 0.042] for office and +1.357 [1.230, 1.484] after the shift. In the gap study weekly used FloorCast for 25% of each split at each horizon. That row measures the combined strategy. Removing data cannot be credited with a general improvement.

These are synthetic Monday windows. Each seed has just 16 calibration blocks at 15 minutes, making the radius the largest absolute residual. The seed intervals quantify variation within a fixed generator. They do not estimate performance differences across real buildings. Better count forecasts alone do not establish accurate origin probabilities, useful parking moves or lower rider waits. Keep automatic selection disabled.

### Running a private building study

Use an authorized dataset containing one record per independent hall call. Verify source completeness and detector uptime separately. A row count cannot prove uptime. Use one matching building revision and export the entire dataset without direction or floor filters. The dataset endpoint defaults to 100 rows. Request `/api/datasets/{id}?format=csv&limit=10000` and verify the dataset's row_count from `/api/datasets`. Keep raw input and results outside Git. Use the canonical export columns, including unique source_event_id, offset-aware observed_at, origin and direction or destination. Passenger count never multiplies a call.

Prepare a JSON document with the following fields.

- `scenario` holds a full FloorCast scenario object with matching floors and learning settings. Set demand.starts_at to week one's local start (YYYY-MM-DDTHH:MM) and demand.minutes to a multiple of 15. Ignore synthetic rate and seed settings for imported data.
- `timezone` is the building's IANA zone, for example `Asia/Kolkata`. Choose windows without ambiguous or nonexistent local minutes.
- `row_count` is the independently checked full dataset count, from 1 to 10,000.
- `coverage` is an array with seven lists of observed minute ranges, one per week. For a 240-minute window, `[[0,240]]` certifies complete monitoring, `[[0,60],[120,240]]` excludes the second hour, and `[]` marks an outage for the entire window. Ends are exclusive. Provide ranges only for known complete minutes.

Run `.venv/bin/python -m scripts.calibrate --observed study.json calls.csv > report.json` with private paths. Input limits are 1 MiB for the manifest and 4 MiB for CSV. Inspect observed_minutes, outside_windows, censored, evaluated blocks and fallback_blocks before interpreting metrics. Missing validation yields no selection. Fewer than nine complete calibration blocks yield no radius. Missing test targets yield no error estimate. The report retains input digests and aggregate statistics. Handle these as private too. The CSV path was exercised with generated exports only. No authorized real traffic records were available.

### Field workflow verification at 6ce5c70

No building records or independent uptime logs were available. A generated integration fixture supplied seven CSV imports of 240 one-call minutes. The session archive returned all 1,680 records across seven versions despite a direction filter on the request. The preflight reported 16 complete 15-minute blocks per split with no fallbacks. Input digests agreed between the preflight and scoring commands. This exercises the pipeline only. All 80 previous synthetic trials and lock digests matched e3a84de when excluding the Git revision field. No field performance estimates were produced.

Use [the field guide](FIELD_STUDY.md) and freeze the local observation windows before inspecting outcomes. An independent recording log is required to distinguish silence from missing data. Position snapshots, maintenance events and load-derived passenger totals lack the hall-call timing and exposure required for this study.

## Synchronous checkpoint delay

Run `.venv/bin/python -m scripts.profile_checkpoints` with FLOORCAST_TEST_POSTGRES pointing to a disposable PostgreSQL 16 Unix socket, e.g. `postgresql:///postgres?host=/path/to/socket-directory`. Use a clean local cluster with peer or local trust authentication. The profiler creates fixture history. Never target a live database. For the baseline copy the same script into the scripts directory of an isolated 4a3c2de checkout. Run baseline then 9d21670 with other tests stopped.

Each sample forces one sequential batch of clock-only saves on paused viewers. Each advances 10 simulated milliseconds, from 10 to 300 ms, without new events. The private socket relay delays each server response chunk. Restore checks compare final snapshots. These are forced saves, not the normal event and one-second checkpoint cadence. Values are median and nearest-rank p95 elapsed milliseconds over 30 batches per cell.

| Delay per response chunk | Sessions | Baseline median | Baseline p95 | Revised median | Revised p95 |
|---|---:|---:|---:|---:|---:|
| 0 ms | 1 | 6.88 | 84.54 | 1.97 | 7.32 |
| 0 ms | 4 | 16.14 | 40.65 | 13.67 | 29.60 |
| 10 ms | 1 | 71.03 | 90.89 | 13.93 | 19.04 |
| 10 ms | 4 | 298.40 | 517.99 | 53.15 | 67.46 |

The isolated comparison excludes earlier exploratory runs with different code or concurrent browser workloads. Small samples, process scheduling, response chunk boundaries and fixed execution order limit interpretation. Even the revised four-session delayed median exceeds the 50 ms scheduler interval. Event-heavy transactions, PostgreSQL TLS, host suspension and end-to-end interactive latency still require provider measurements.

## Local deployment rehearsal at bf2a1b6

Run `bash scripts/check-staging.sh` using the prerequisites in CLOUD.md. A generated residential fixture was paused after boarding behind Nginx 1.26.3. The PostgreSQL 17.12 logical backup restored into a second database in the temporary cluster. The source database stopped accepting connections. With the original test session, the second worker matched the paused display clock, archive, view, complete fixture event history and forecast. Playback reached 10 simulated seconds and the recovered database recorded more events for the same run. The test verified the application's TLS database connection and writer lock in both databases. It does not measure public latency, disaster recovery time, provider sleep or remote availability.

## Correction Phase 1 • withdrawal attribution regression

Use the frozen withdrawal scenario in scripts/validate_research.py. Compare each selected run with the corresponding v2 research run by seed and policy. This is a regression fixture selected because a split occurred. It cannot estimate a policy effect.

```python
from floorcast.benchmarks import run
from scripts.validate_research import studies

spec = dict(studies())["withdrawal"]
for version in (2, 3):
    result = run(spec.model_copy(update=dict(
        seeds=(61201,), policies=("collective", "horizon"), version=version
    )))
    for trial in result["runs"]:
        calls = trial["calls"]
        print(trial["policy"], len(calls), sum(len(c["portions"]) for c in calls))
        print(next(c for c in calls if c["id"] == "auto-265"))
```

Each arm had 421 test calls and 422 served portions. E1 took two riders from L5 to L6 on its sweep after 3,629 ms. E2 took one by joint travel assignment after 10,188 ms. The passenger-weighted wait was (2 × 3,629 + 10,188) / 3 = 5,815.33 ms. Each v2 run matched the corresponding archived JSON run. Removing the added portion reasons from each v3 run gave the identical JSON run, including events and metrics. No full policy study or real-world measurement was performed for this correction.

Additional deterministic stress check from the repository root, outside the regular three-seed regression set, passed for seeds 0 through 99. Each scenario submits 33 requests and runs twice, checking identical events, per-request balances, seat and rated mass limits, restricted access and withdrawal alongside delayed sensors. These are generated test cases with known, equally distributed integer masses. They do not cover every possible input or establish a service advantage.

```sh
.venv/bin/python - <<'PY'
from tests.test_accounting import test_conservation_with_delayed_sensors_and_withdrawal
for seed in range(100):
    test_conservation_with_delayed_sensors_and_withdrawal(seed)
PY
```

## Correction Phase 2 • cabin position and replay consistency

Run `.venv/bin/python -m pytest -q tests/test_pages_replay.py` and `npx playwright test e2e/motion.spec.ts` after the normal build. The Pages build runs the same Python trace. There are 221 snapshots from 0 to 22 seconds at 100 ms intervals. E1 starts at L0 with one rider bound for L5. At 0.5 seconds two riders call E2 from L5 for L0. At one second two riders call from L1 for L3 and board E1 on its upward sweep.

At four seconds E1 has moved (4 − 3) / 2 = 0.5 floors. E2 has moved (4 − 3.5) / 1.5 = 1/3 floor downward. At five seconds they land on L1 and L4. At six seconds occupancies are three and two. The last door closes at 22 seconds with five delivered. A second run with 700 ms sensor delay yields matching car states for every sampled time in the original run and drains the last delayed packet at 22.7 seconds.

The first 2D measurement gave 0.93 and 3.93 at five seconds. The old test asserted CSS bottom positions, missing the displacement of the cabin centers. Measure center displacement in actual row pitches instead. For 3D compare screen-space displacement of projected cabin labels to the front camera's floor pitch within two pixels. The controlled WebSocket fixture supplies paused server snapshots and reconnects at four seconds. A separate live test exercises real connection recovery. These checks sample selected states and do not measure frame rate.

Independent review caught mutable floor counters in the initial export. Retained snapshots could show final floor totals at time zero. Copy the floor entries before retaining each snapshot. Check every frame after capture for waiting, boarding, exit and occupancy consistency. No service or policy improvement follows from this visualization test.

## Correction Phase 3 • building configurations

Run `.venv/bin/python -m pytest -q tests/test_profiles.py` and, after building, `npx playwright test e2e/configuration.spec.ts`. Each preset supplies its own local start time and 30-minute schedule. The default seed is 42. Count calls with `len(generate(preset(category)))` and riders by summing request counts. These are synthetic demand examples. The different populations and schedules preclude ranking policies from this table.

| Preset | Calls | People | Distinct directed routes |
|---|---:|---:|---:|
| Residential | 84 | 166 | 25 |
| Hospital | 134 | 267 | 21 |
| Office | 212 | 427 | 47 |
| Mall | 200 | 404 | 28 |
| Hotel | 91 | 177 | 23 |
| Education | 131 | 261 | 16 |
| Custom | 30 | 68 | 6 |

For each preset and each seed from 0 through 19, change only the dispatch policy on the serialized scenario. Compare the complete generated request tuple to the original for group, nearest, directional and FCFS. All 560 comparisons matched. These test exogenous demand only. In a separate residential check, marking L5 staff-only led to 20 rejected requests and 124 delivered passengers. The residential generator retains intended trips, including inaccessible routes. The eligibility filter rejected every affected public party before assignment.

The seed 73 regression edits the basement, fleet and schedule before serialization and checks all three demand modes. The browser test imports a hospital configuration with seven fractional fields, exercises hidden-field validation, edits the rate and compares the download and re-imported scenario to the expected values.

## Correction Phase 4 • observation integrity and snapshot recovery

Reproduce with `.venv/bin/python -m pytest -q tests/test_datasets.py tests/test_field_study.py tests/test_postgres.py` using a disposable FLOORCAST_TEST_POSTGRES database. All observations in these checks are generated fixtures.

- A two-call CSV became version 1. A JSON append added a third call at version 2. After reopening SQLite the selected v1 read retained the original rows, IDs and source digest. Its CSV, JSON and Excel previews each returned two exact duplicates, zero additions and zero errors. The study ZIP contained the exact same unfiltered CSV. A separate PostgreSQL restart check recovered one original row at v1 and two at v2.
- A timestamp with seven fractional digits previously collapsed onto an existing microsecond timestamp. An invalid +00:60 offset was accepted. Both rows now fail preview and block the entire commit. Duplicate recognized JSON keys and a boolean direction also produce row errors.
- Seven synthetic weekly windows each contained calls in the first 20 minutes. Extending independently recorded uptime to include the silent minute immediately afterward increased the count of covered minutes from 20 to 21 per window. In the test split the one-minute complete target count also changed from 20 to 21. The input calls were identical.
- A versioned export may exceed the upload limit. Independent review verified a 2,001-row CSV needed splitting. Keep each re-import within both 2,000 rows and 1 MiB. The dataset cap is 10,000 observations.

These tests check data handling. No measured building performance follows from them.

## Correction Phase 5 • matched office fleet

Reproduce with `.venv/bin/python -m floorcast.benchmarks --manifest docs/studies/fleet-office.json > office.json`. The frozen office preset uses 30 simulated minutes per seed, seeds 7101 through 7105, no warm-up, no withdrawal and no model selection. All nine policies received the same traffic digest within each seed. The table averages five seed summaries equally, including the individual p95 values. The final column shows paired mean wait differences versus collective in seconds with two-sided 95% Student t intervals across seeds.

| Policy | Mean s | p95 s | Empty floors | Parking moves | Wait ≥60 s (people) | Δ s [95% interval] |
|---|---:|---:|---:|---:|---:|---|
| Collective | 7.644 | 19.895 | 547.4 | 0 | 0 | reference |
| FCFS | 13.952 | 35.484 | 638.8 | 0 | 0 | +6.308 [2.942, 9.674] |
| Nearest | 12.933 | 33.659 | 620 | 0 | 0 | +5.289 [2.370, 8.208] |
| Directional | 13.554 | 39.840 | 619.6 | 0 | 6.2 | +5.910 [2.996, 8.825] |
| LOOK | 8.449 | 20.734 | 557.2 | 0 | 0 | +0.805 [−0.046, 1.657] |
| SCAN | 10.243 | 29.434 | 700.8 | 0 | 0 | +2.599 [1.483, 3.716] |
| Fixed | 7.628 | 19.993 | 547.2 | 0.8 | 0 | −0.016 [−0.041, 0.009] |
| Adaptive | 7.545 | 19.584 | 548.4 | 1.6 | 0 | −0.099 [−0.233, 0.036] |
| Horizon | 7.628 | 19.993 | 547.2 | 0.8 | 0 | −0.016 [−0.041, 0.009] |

All runs finished with zero unserved passengers after draining. Aging promotes old requests but cannot guarantee boarding by 60 seconds. FCFS, nearest and directional change both dispatch and cabin sharing. LOOK changes dispatch alone. SCAN also sweeps to the terminal. Only fixed, adaptive and horizon change parking alone here. None shows a clear wait advantage. The four horizon moves across five office seeds concern different inputs from the previous 100-trial study. Five seeds, one synthetic scenario and unadjusted intervals make these exploratory comparisons. Empty floors measure travel, not electrical consumption.

## Correction Phase 6 • forecast reliability during outages

Run `.venv/bin/python -m scripts.validate_horizons` for the separate warm-up study. Two runs produced identical JSON. Weekly had the lowest held-out 15-minute MAE across its five families. The seven-week protocol above gives the candidates comparable chronological access to history and exposes a weakness under schedule change.

Run `.venv/bin/python -m scripts.calibrate --stress > calibration-stress.json` for the original four conditions and two additional outage conditions. The original four conditions matched the default command exactly. The stress cases reuse the 20 office seeds 73101–73120. Only week 6 loses monitoring from 09:00 until 10:00. Week 7 keeps exactly the same targets as its corresponding complete-data control. The shift ends the peak at 09:00 in week 7. The outage removes 60, 12 and 4 calibration blocks respectively, leaving 180, 36 and 12. All 240, 48 and 16 test blocks remain available. Selection uses week 5 only.

Mean absolute error counts hall calls per block. Coverage measures the fraction of test counts within the nominal 90% interval. The final column gives paired 95% Student intervals for weekly minus FloorCast MAE over seeds.

| Office condition | Minutes | FloorCast MAE | Weekly MAE | EWMA MAE | FloorCast coverage | Weekly coverage | Paired interval |
|---|---:|---:|---:|---:|---:|---:|---|
| Repeating | 1 | 0.885 | 0.934 | 0.894 | 89.7% | 90.6% | [0.031, 0.067] |
| Repeating | 5 | 2.217 | 2.165 | 2.330 | 92.1% | 90.4% | [−0.146, 0.042] |
| Repeating | 15 | 5.172 | 3.775 | 5.762 | 95.3% | 93.1% | [−1.768, −1.026] |
| Shift | 1 | 0.720 | 1.018 | 0.726 | 93.4% | 88.8% | [0.278, 0.318] |
| Shift | 5 | 1.946 | 3.303 | 2.095 | 93.5% | 72.6% | [1.230, 1.484] |
| Shift | 15 | 5.126 | 8.067 | 5.986 | 94.1% | 70.9% | [2.556, 3.326] |
| Outage | 1 | 0.884 | 0.919 | 0.894 | 86.2% | 89.7% | [0.022, 0.048] |
| Outage | 5 | 2.190 | 2.127 | 2.330 | 89.8% | 87.2% | [−0.150, 0.024] |
| Outage | 15 | 4.969 | 3.727 | 5.762 | 95.9% | 88.1% | [−1.521, −0.963] |
| Shift and outage | 1 | 0.718 | 0.759 | 0.726 | 91.0% | 93.1% | [0.028, 0.056] |
| Shift and outage | 5 | 1.913 | 1.903 | 2.095 | 93.2% | 89.7% | [−0.136, 0.116] |
| Shift and outage | 15 | 4.900 | 4.260 | 5.986 | 94.1% | 85.0% | [−1.007, −0.273] |

The outage also changes online learning and forces weekly to use FloorCast on 25% of test blocks. That fallback coincides with the changed peak hour. The improved error in the combined condition cannot establish that missing observations help. Under shift alone, the FloorCast 15-minute interval averaged 28.79 calls wide versus 18.60 for weekly. More coverage can cost precision. These exploratory intervals have no multiple-comparison adjustment. All observations are synthetic and these scores say nothing directly about passenger waiting times.

## Correction Phase 7 • why parking rarely activates

Reproduce from the repository root with `.venv/bin/python -m scripts.audit_parking > parking-audit.json`. Each pair uses one generated demand stream, identical initial conditions and shared-car group service. The comparator stays at the last landing. The contender uses the existing 1/5/15-minute policy. No scoring parameters were fitted. Traffic digests, event digests and metrics for both arms matched all 200 corresponding archived research runs and all ten Phase 5 office runs. The extra ten runs change only the office idle delay to 180 seconds. These are sensitivity checks on previously seen synthetic scenarios.

Counts below cover planner evaluations after the study cutoff. A car may have several reviews in one idle period. Repeated seed identifiers across scenarios and repeated decisions within cars make these counts unsuitable as independent statistical samples.

| Scenario | Insufficient evidence | Zero adjusted rate | No positive saving | Below margin or tied | Moves |
|---|---:|---:|---:|---:|---:|
| Steady | 1183 | 3763 | 88 | 84 | 0 |
| Peak | 2436 | 1861 | 54 | 94 | 0 |
| Irregular | 2602 | 1875 | 131 | 181 | 0 |
| Withdrawal | 1310 | 1900 | 93 | 135 | 0 |
| Congestion | 97 | 46 | 0 | 0 | 0 |
| Office, 90 s | 0 | 0 | 3 | 4 | 4 |
| Office, 180 s | 0 | 0 | 0 | 0 | 0 |

None lacked an eligible unreserved target after the evidence check. In the five original families, 9,445 of 17,933 evaluations clipped all projected minute rates to zero after subtracting predictive count standard deviation. That includes ordinary arrival variability, so a positive raw rate can still yield zero. Another 7,628 evaluations lacked usable evidence. Of the remaining 860, 366 had no positive uncertainty-adjusted coverage saving. The other 494 failed to clear travel cost, required benefit and any reversal penalty. No moves occurred. Wait, travel, starvation and worst-origin wait differences were zero.

The office preset uses three cars, different traffic and a 30-minute demand window with no warm-up. Its 90-second timer allowed eleven evaluations. With 180 seconds, none reached the planner. There were 597 and 569 passenger-triggered timer or movement cancellations respectively. Cancellations are separate from planner outcomes and include timers interrupted before any evaluation. The observation window can also expire before a deadline. This does not isolate the effect of changing delay in the five longer studies.

| Horizon minus collective, office 90 s | Mean across five paired seeds | 95% Student interval |
|---|---:|---:|
| Mean wait (ms) | −15.93 | [−41.24, 9.39] |
| Passenger p95 wait (ms) | +98.40 | [−174.80, 371.60] |
| Worst origin mean wait (ms) | +257.56 | [−457.55, 972.68] |
| Empty floors | −0.20 | [−2.42, 2.02] |

Worst origin is the maximum of the passenger-weighted mean waits by pickup floor in each run. The maximizing floor may change. Each split portion contributes its own count and wait. Pairs with unserved people are excluded from this statistic. No office passenger went unserved or waited at least 60 seconds. All four intervals include zero and are exploratory without multiplicity correction. No demonstrated service or energy advantage warrants changing the default.

## Correction Phase 8 • delayed shared-car observations

Run `.venv/bin/python -m scripts.audit_sensors > sensor-audit.json`. Two runs produced byte-identical JSON. Seeds 17, 42 and 91 change virtual instrument noise. Each seed runs the same 50 cycles at each loss probability. Every 30 seconds two parties at L0 request L2 and L1 respectively, each with two riders and total masses of 130 and 180 kg. One rider of 75 kg requests L1 to L2 half a second later. A single six-seat collective car serves all five. There are 250 passenger exits in each of nine trials, including complete channel loss.

Packets arrive 2.5 seconds after acquisition. Score rounded cabin estimates against the physical occupancy captured at transfer. Reconstruct the queue at each arrival and boarding in acquisition order, including simultaneous events. Each cell gives available samples out of 900 and pooled mean absolute error in people over those available samples. Missing readings contribute no error term. Loss is applied per channel, independently of the separate hall feed. Default missed crossings, false positives, reversals and load noise remain enabled.

| Channel | No channel loss | 20% loss probability | Complete loss |
|---|---:|---:|---:|
| Bidirectional counter | 900 / 1.082 | 724 / 1.337 | 0 / unavailable |
| Cabin weight | 900 / 0.000 | 708 / 0.000 | 0 / unavailable |
| Depth count | 900 / 0.118 | 719 / 0.111 | 0 / unavailable |
| Fused cabin occupancy | 900 / 0.026 | 894 / 0.092 | 0 / unavailable |
| Floor queue | 900 / 0.069 | 739 / 0.080 | 0 / unavailable |

The fixed masses favor rounding the weight estimate at 75 kg per rider. Weight had the lowest observed error but supplied 186 fewer estimates than fusion under partial loss. The channels have different missing samples. Repeated cycles and three noise seeds give limited evidence. These are virtual instruments. No hardware accuracy, safety certification or waiting-time improvement follows from this test.

The combined recovery regression saves three riders from two parties aboard a draining car at 1.2 seconds. Its cabin link and hall feed are down and telemetry remains in flight. SQLite and disposable PostgreSQL replay produced identical subsequent events and snapshots to uninterrupted operation. Three onboard riders exited before the car went offline, one new request was explicitly unserved and one passenger rode after restoration. The first minute was censored. Only the next fully monitored minute entered rate estimation.

## Correction Phase 9 • paired benchmark audit

Run `.venv/bin/python -m scripts.validate_research ../research-results --metrics-v5`. This produces five compact JSON reports. Pass any one to `.venv/bin/python -m floorcast.benchmarks --manifest PATH` for full per-call details. Without the flag the original protocol still writes v2 reports. The compact report compares every arm against collective. The full report uses the first policy, FCFS. Check effective settings before attributing differences to a single policy feature.

All 800 policy runs and 20 healthy controls matched the archived v2 traffic and event digests and every original per-run metric. An independent reconstruction using arrival plus portion wait and ride times matched the new waiting and onboard counts across all 820 runs. Passenger-weighted worst-origin means also matched. The study reuses 20 seeds per scenario, with 30 warm-up minutes and six test hours. Results below average seed summaries equally. P95 is the mean of the seed percentiles. No terminal rejections occurred after drain.

| Collective service | Mean wait s | P95 s | Journey s | Worst origin s | Window exits/h | Waiting at end | Aboard at end | Empty floors | Occupied floors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Steady | 4.514 | 11.013 | 13.043 | 7.089 | 96.94 | 0.10 | 0.10 | 500.30 | 808.00 |
| Peak | 5.666 | 14.345 | 14.567 | 7.668 | 164.29 | 0.15 | 0.25 | 952.95 | 1419.20 |
| Irregular | 5.011 | 12.623 | 13.829 | 6.971 | 123.00 | 0.00 | 0.30 | 684.85 | 1063.40 |
| Withdrawal | 5.451 | 13.796 | 14.280 | 7.576 | 141.84 | 0.15 | 0.10 | 830.55 | 1225.80 |
| Congestion | 2000.336 | 4064.445 | 2023.846 | 2352.206 | 147.91 | 89.35 | 1.10 | 1230.65 | 1419.75 |

All contrasts below are contender minus reference. Two-sided 95% Student intervals use paired seed differences within each scenario. They are exploratory without a multiple-comparison adjustment. No tuning or automatic selection was performed.

- Under single-car congestion LOOK reduced mean wait by 18.75 s [−27.59, −9.91] and worst-origin mean by 20.31 s [−30.54, −10.08] versus collective. Its mean wait still exceeded 33 minutes. Collective averaged 900.45 people waiting at least 60 s. LOOK reduced that count by 4.60 [−7.09, −2.11]. The other four scenarios favored collective over LOOK on mean wait.
- Adaptive parking changed irregular mean wait by −5.38 ms [−9.21, −1.55] and empty distance by +0.60 floors [−0.015, 1.215]. A few milliseconds in one synthetic family do not justify deployment. Horizon parking matched collective on wait and movement in all five families.
- With the horizon policy, the scheduled withdrawal raised mean wait by 77.28 ms [55.39, 99.16] against healthy controls. The scenario uses a particular withdrawal window. This estimate does not generalize to failures at other times.
- Across policies, one-minute forecast MAE matched within each scenario. The collective means were 0.734, 0.937, 0.820, 0.868 and 0.917 calls per minute in table order. Matching errors are a consistency check because the predictor and exogenous calls are shared. See Phase 6 for model comparisons.

No real building data or electricity measurements entered this analysis. Report the travel index only as a proxy. Replaying archived inputs checks reproducibility and adds no independent field evidence.

## Correction Phase 10 • local recovery and checkpoint latency

Three lifecycle regressions failed before correction. A running 1× session at 375 ms returned at 0 after orderly shutdown. A quiet one-minute run with its last save at 59,500 ms completed on screen but stayed running at 59,500 ms in the archive. An archive read at 1,799,999 ms did not prevent idle eviction at 1,800,001 ms. See tests/test_session_lifecycle.py for the injected-clock reproductions. Two concurrent WebSockets now recover paused at 375 and 750 ms on SQLite and PostgreSQL. A failed SQLite shutdown write in one session retains its previous durable state while another recovers at 400 ms.

At the 100-session limit a new session received 503 and an existing owner could still fetch its archive. A controlled experiment test held the worker slot before launching a real two-policy trial. A second submission received 429, while play and pause completed during the hold. This checks admission and control routing. It does not estimate latency under 100 active simulations.

The local Nginx rehearsal used PostgreSQL 17.12, TLS, WSS and a fresh logical restore into a second database on the same cluster. The original database refused further connections. The paused browser recovered its view, event history, forecast and saved v5 report. A separate 390 × 844 browser context with the same role retained its own running fixture as paused after the restart. Both before and after recovery, that context received 404 for the first browser's run and experiment.

The checkpoint profiler used PostgreSQL 16.2 on a local Unix socket. Each cell measures 30 forced batches of sequential clock-only writes with snapshot equality checked after recovery. See the synchronous checkpoint protocol above for the relay and timing method.

| Added delay per reply chunk | Sessions | Median batch ms | P95 batch ms |
|---|---:|---:|---:|
| 0 ms | 1 | 1.51 | 2.66 |
| 0 ms | 4 | 5.82 | 24.85 |
| 10 ms | 1 | 13.00 | 21.04 |
| 10 ms | 4 | 56.05 | 67.82 |

With four delayed writes the median exceeded the 50 ms ticker interval. Keep the service and database close and measure real deployment latency before scaling. The 10 ms injection applies per response chunk. It is not a measured network round trip. The rehearsal establishes neither provider uptime nor off-site disaster recovery.

## Correction Phase 11 • collection workflow rehearsal

Run `.venv/bin/python -m pytest -q tests/test_field_study.py tests/test_calibration.py`. The export fixture generates 20 registered calls in each of seven four-hour windows, 140 total. Its independent synthetic uptime file yields 240 observed minutes per week and 16 complete 15-minute calibration blocks. Matching preflight permits scoring. Changed manifest bytes, shortened uptime, altered revision, duplicate keys and a numeric substitution for a boolean are rejected before evaluation. The fixture repeats by construction and provides no estimate of field accuracy.

No authorized building observations were available. Field bias, interval coverage, drift, generalization and service impact remain unknown. Freeze the collection design in FIELD_STUDY.md before observing outcomes. Keep automatic model selection disabled. A future forecast comparison needs separate paired service evaluation before claiming operational benefit.

### PostgreSQL archive recovery diagnostic

The first full run failed at the immediate reopen in tests/test_fault_recovery.py. Against a fresh local PostgreSQL database, opening and closing floorcast.postgres.Postgres 150 times in sequence reproduced one contention failure. Waiting 50 ms and trying again succeeded. With one internal retry all 150 opens completed in a separate run. These small runs expose a timing hazard and cannot estimate an external failure rate. The mocked regression forces a busy then available result. The live database test still checks refusal of a second writer.

## Correction Phase 12 • communicating existing results

Slides 8, 10 and 11 use the correction 6, 5 and 9 tables respectively. The two forecast conditions illustrate the effect of a test-week shift. Refer to correction 6 for outages and shorter horizons. The short office comparison had four horizon parking moves. The longer 100-run comparison had none. The five-rider replay is a deterministic functional example. No new trial, performance estimate or field result is implied.

## Final audit • reproducibility and control integrity

The 45 matched office trials were rerun. The five full v5 reports were reaggregated from 800 policy outcomes and 20 healthy controls. All six synthetic calibration summaries were recomputed from their saved trials. Results matched the archived values. See RESEARCH_AUDIT.md for the scope of each check. No independent data were added. A v5 summary now rejects missing or mismatched healthy controls, inconsistent withdrawal estimates and extra policy rows.

## Deployment rehearsal • separate cluster restore

A clean production build ran the disposable drill documented in CLOUD.md. With the original cluster stopped, a new PostgreSQL 17 cluster accepted the logical backup under a recreated role. TLS and exclusive writer ownership passed. Two browser sessions retained distinct archives. The saved study, first paused snapshot, forecast and events matched. Both moving cars recovered paused with two passengers each. After resuming, four passengers exited and both cars were empty at the opposite floors with zero waiting or unserved. The original fixture finished at ten simulated seconds. These are local recovery checks under orderly shutdown. No provider availability or crash-loss guarantee follows.

## Recurring rush study • Phase 1 regression and validation

Run `.venv/bin/python -m pytest -q tests/test_recurring.py` and `.venv/bin/python -m scripts.validate_rate_gate` from the repository root. This phase uses deterministic test fixtures and a separate synthetic validation sample. The twelve-week dataset and passenger-level evaluation belong to later phases.

### Recurring origins

The test advances 20,160 consecutive local minutes starting Monday at 18:00. Each day between 18:00 inclusive and 18:05 exclusive, ten calls per minute start at L5 and one at L0. Elsewhere one call per minute rotates over ten floors. Forecast the next Monday at 18:00 before observing its arrivals. L5's simulated share during the rush is 10/11, or 90.91%.

| Model | Predicted L5 share | Calls/min | Drift alerts |
|---|---:|---:|---:|
| demand-v1 | 10.04% | 1.00 | 27 |
| demand-v2 | 90.02% | 11.00 | 0 |

The initial failing test used only 65 minutes around each daily rush and yielded 32.81% on v1. The committed test includes the entire day to exercise the daily decay and both edges of each rush. These results depend on the synthetic inputs. The tests also exercise a single anomalous day, persistent changes, missing exposure, seeded origins, archive recovery and first-day projections.

### Moderate-rate parking

At L0 with two seconds per floor, the test gives the controller fifteen equal projections. Each has 0.8 calls per minute, 100 minutes of effective exposure, 90% L5 and 10% L0 origin probability, and a 0.03 standard deviation on each origin share. The original gate clipped the rate to zero. Horizon-v2 chose L5. Estimated pickup benefit of 4,062 ms cleared the 2,500 ms travel penalty and 500 ms minimum benefit. A higher movement cost makes the same test hold. These values are planner estimates. Measuring average waiting time and empty floors requires a separate paired experiment.

### Validation design

Seed 48017 generates 2,000 independent validation draws for each combination of six means (0.1, 0.3, 0.6, 1, 1.5 and 3 calls/minute) and four exposures (1, 5, 30 and 120 minutes). For each draw sample a Gamma rate, then record whether the first exponential arrival occurs within one minute. Minimize average squared probability error (Brier score) across these 48,000 binary outcomes.

| Excess variance multiplier | Validation Brier score |
|---|---:|
| 0.5 | 0.166469 |
| 1.0 | 0.165957 |
| 2.0 | 0.166988 |

The selected multiplier was 1.0. The validation generator follows the same Gamma–Poisson assumptions as the policy. This verifies calibration under that assumption. There is no field evidence or measured waiting-time benefit here. Prior frozen office trials and the recorded Pages snapshot were used solely for compatibility checks.

The end-to-end simulator test uses a separate, higher-rate fixture. Twenty one-person trips leave L5 for L0 five seconds apart. A collective car with ten places serves all twenty, then makes one empty L0 to L5 move after its 180-second idle period. It remains at L5 through the end of the check. This verifies execution independently of the 0.8 calls/minute planner test.

## Recurring rush study • Phase 2 synthetic dataset

The frozen seed 42 fixture contains 21,148 calls for 27,239 passengers over twelve weeks. The chronological split contains 14,412 training calls, 3,384 validation calls, 1,575 normal-test calls and 1,777 shifted-test calls. See [data/README.md](../data/README.md) for generation, date boundaries, events and traffic assumptions. The SHA-256 of calls.csv is `5fe136f9bee31b8c85a3ea13ccfc9d02cec0ca83d5e81a347b78511ce2b9d673`.

Among working-day L5-to-L0 calls from 16:00 through 18:59, the median timestamp was 18:07:48 in week 11 (172 calls) and 17:13:39.5 in week 12 (206 calls). These medians reflect random daily offsets, traffic variation and background calls. The scenario injects the change at the start of week 12. The fixture tests verify row shape, valid floor pairs and directions, timestamp order, deterministic regeneration and separation between quiet and event days. These are properties of the inputs. Forecast and passenger outcomes require subsequent evaluation.

## Recurring rush study • Phase 3 simulated forecast comparison

Run `.venv/bin/python -m scripts.rush_forecast` after setup. Seed 42, fixed +05:30 local time, complete observation, one count per CSV request regardless of party size. Training covers weeks 1–8. Select the smaller mean Poisson deviance on weeks 9–10. Both candidates use 100 iterations with the locked scikit-learn defaults for learning rate and minimum leaf size. The chosen 15-leaf limit stays fixed for both test weeks. Two CPU threads were allowed. One instrumented cloud run used about 305 MiB peak process RSS and took 10.5 seconds after imports. This is a resource check on this machine.

Every five minutes issue three forecasts for the next disjoint five-minute bins. The last two issue times in each split are omitted to keep complete labels. Count MAE and RMSE average over 2,014 issues × 3 leads × 10 floors per week, including quiet periods. Top-hit scores only nonempty issue–lead pairs. Any true co-leader counts as correct and predicted ties receive expected credit under uniform tie breaking. Overlapping predictions are correlated. There are 430 and 519 distinct nonempty target bins respectively.

Uniform uses the training mean per floor-bin. Recent repeats each floor's last six-bin mean. Weekly averages earlier occurrences of the same weekday and slot. Both DemandModel versions ingest complete minutes up to the forecast issue and project each target slot's rate times five times origin probability, with zero on missing evidence. Each model uses its default pure settings. Earlier test observations can update subsequent features or baseline histories. No test data select the trees.

```text
Validation leaves=15 Poisson deviance=0.225897
Validation leaves=31 Poisson deviance=0.233691
Selected leaves=15
week model MAE RMSE top-hit active-issue-lead-pairs
11 uniform 0.161156 0.652409 12.16% 1290
11 recent 0.111930 0.623799 28.37% 1290
11 weekly 0.094163 0.492417 34.02% 1290
11 demand-v1 0.116384 0.580793 28.88% 1290
11 demand-v2 0.095266 0.487579 35.02% 1290
11 boosted 0.084259 0.442168 36.78% 1290
12 uniform 0.170076 0.676174 12.12% 1557
12 recent 0.125417 0.639415 26.26% 1557
12 weekly 0.103017 0.562581 29.60% 1557
12 demand-v1 0.134858 0.618436 25.19% 1557
12 demand-v2 0.101623 0.519113 33.29% 1557
12 boosted 0.107675 0.814539 34.34% 1557
```

The booster led all three week 11 metrics. In week 12 it still ranked the busiest floor most accurately, but demand-v2 had the lowest MAE and RMSE. The boosted RMSE was worse than uniform. Inspecting the week 12 maximum predicted count revealed 46.76 calls from L5 for Monday 17:10–17:15 at lead zero, against six observed. Squared errors heavily penalize such misses. Keep this failure visible. The weeks also differ in calendar and event mix. These single-seed results establish neither a causal shift effect nor a passenger waiting benefit.

## Recurring rush study • Phase 4 simulated integration check

Run `.venv/bin/python -m scripts.rush_live` from the repository root. The script repeats Phase 3 model fitting and validation selection. It starts the two empty office cars at L0 and L5 on Monday March 16, 2026 at 17:50 local time. Earlier observed calls supply the lag features. It queues the next 30 minutes of seed 42 synthetic traffic and records decisions through 18:20. The script prints elapsed milliseconds. The two repeated runs printed byte-identical output.

The window included 51 hall calls and 22 parking starts. A start can be interrupted. Cancelling a scheduled check also emits parking_cancelled. Neither count measures completed journeys. At 279 seconds E2 began a 16-second trip to L8 in anticipation of the next bin. At 600 seconds E2 began a four-second trip to L5 based on the refreshed current bin. The model did not preposition at L5 ahead of 18:00 in this example. No comparison, drain or service improvement is implied.

Separately, `.venv/bin/python -m pytest -q tests/test_placement.py` exercises a controlled weekly peak with both cars at L0. Exactly one leaves at 285 seconds and reaches L5 at 295 seconds for demand expected at 300 seconds. Other tests cover off-mode medians, restricted stops, replay, reservations, call priority, sparse history, causal feature cuts, missing coverage and cooldown checks. These are mechanism tests. The next phase must use common traffic and initial conditions to estimate wait and travel effects.

## Recurring rush study • Phase 5 simulated passenger service

Read [the frozen comparison protocol](RUSH_PROTOCOL.md) first. The inputs are generated using scripts/make_dataset.py for seeds 42 through 51. Regenerate the entire study or recompute the summaries from stored results.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 OMP_WAIT_POLICY=PASSIVE \
  .venv/bin/python -m scripts.rush_study ../scratch/rush-repeat --workers 3
.venv/bin/python -m scripts.rush_study ../scratch/rush-summary \
  --from-seeds docs/studies/rush/seeds.json
```

The default single worker needs less memory. Each seed runs 14 days × 5 policies. Each day starts at midnight in the local study calendar. Forecast histories include earlier calls, while trips and reservations start fresh. The same synthetic inputs go to each policy. Comparisons are conditional on the calendar, generator, two-car office and daily resets. Seed 42 was also used in earlier development. These are simulated held-out periods within the same scenario family.

- [Seed records](studies/rush/seeds.json) include source SHA-256, model leaf limit, passenger and window counts, and passengers still waiting or aboard immediately **before** the window ends. A boarding at exactly the end belongs to the drain for that arrival cohort. All waits include service after the boundary.
- [Policy means](studies/rush/means.csv) average each seed's mean wait and p95 in seconds, percentage strictly above 30 seconds and empty floors per day or rush window. Distance includes empty pickup and repositioning segments. It is an operational proxy, with no measured electrical consumption.
- [Paired differences](studies/rush/paired.csv) use policy minus baseline. Negative favors the named policy on all four metrics. Percent differences are percentage points. The 240 nominal intervals are descriptive and unadjusted for multiple comparisons. With ten seeds each interval uses nine degrees of freedom and a 2.26216 critical value.

The oracle uses only the next future origin and time. All cars retain physical travel times, dispatch, service constraints and priority over speculative motion. The oracle shares the median cooldown. It represents extra information and can still choose a poor action or miss a call while busy. Its achieved wait is not a theoretical lower bound.

### Findings

The 700 daily simulations replayed the same 44,564 simulated passengers per policy across ten seeds. All arrived as scheduled and completed service through drain. Empty travel increased for both forecasts versus last-floor service.

| Week and window | Last floor mean (s) | Weekly mean (s) | Boosted mean (s) | Boosted minus last (s), 95% CI | Extra empty floors vs last, 95% CI |
|---|---:|---:|---:|---:|---:|
| 11 full day | 10.12 | 7.49 | 7.51 | −2.60 [−2.94, −2.27] | 138.1 [117.1, 159.2] |
| 11 morning | 10.89 | 7.41 | 7.67 | −3.22 [−3.51, −2.94] | 47.0 [40.1, 53.9] |
| 11 exit | 11.09 | 8.35 | 8.35 | −2.74 [−3.17, −2.31] | 31.3 [25.7, 36.8] |
| 12 full day | 9.65 | 6.95 | 6.90 | −2.76 [−3.06, −2.45] | 166.2 [139.0, 193.3] |
| 12 morning | 10.62 | 7.15 | 7.40 | −3.22 [−3.47, −2.97] | 55.4 [48.2, 62.7] |
| 12 exit | 10.10 | 10.12 | 7.91 | −2.19 [−2.51, −1.88] | 17.6 [14.9, 20.3] |

Weekly and boosted parking had similar whole-day means. Boosted minus weekly was +0.03 s [−0.24, +0.30] in week 11 and −0.05 s [−0.37, +0.27] in week 12. During the shifted exit window, boosting saved 2.20 s [1.88, 2.53] relative to weekly at a cost of 9.0 additional empty floors [6.4, 11.6]. In the same week's morning window boosting was slower by 0.25 s [0.05, 0.44]. This is a within-window service comparison. The method may react to recent arrivals during a rush. These metrics cannot establish pre-rush anticipation.

Whole-day p95 changes versus last floor were −0.30 s [−0.78, +0.18] and −1.70 s [−2.18, −1.22]. The corresponding shares waiting over 30 seconds changed by −0.26 [−0.36, −0.16] and −0.07 [−0.16, +0.02] percentage points. Neither tail measure consistently improved across both weeks.

Validation exposed instability. The 31-leaf model produced invalid means for seeds 44 and 50. For seeds 43, 49 and 50 even the selected candidate had validation deviance above 10³⁰. Retaining these results tests the frozen rule under failure. Placement depends on normalized shares and a minimum rate gate, so shorter waits cannot establish reliable demand counts. Keep the simpler weekly baseline and investigate regularization on fresh training and validation streams before making a model choice.

## Recurring rush study • Phase 6 simulated replay

Run `bash scripts/build-pages.sh` and `npx playwright test -c playwright.pages.config.ts`. The comparison uses the seed 42 office CSV for March 16 from 17:50 inclusive to 18:20 exclusive in local time. Both fleets start at L0 and L5 with no pending trips. The model uses only history before the start for its initial lag inputs. The viewer's shared clock covers 51 calls and 70 passengers. The stay-at-last-floor run ended at 9.87 seconds mean wait and 209 empty floors. Predictive parking ended at 7.10 seconds and 229 empty floors with 22 parking starts. Both served all 70 passengers. The comparison payload measured 81,898 bytes before compression.

The short recording starts from reset and does not cover the entire jitter range used in the Phase 5 exit study. Treat it as one illustration. The README table comes from `.venv/bin/python -m scripts.rush_table` and reports whole-day seed means. The GIF samples the rendered comparison timeline at one simulated second per frame from 18:09:54 through 18:11:22.

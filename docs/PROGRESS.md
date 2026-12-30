# Recurring rush study • Phase 6

Local implementation 68c9051 on main. Release and licence pending. The default Pages route compares simultaneous SVG replays of simulated office traffic. It shows recorded five-minute probability distributions, seekable decisions, cumulative mean waits and empty travel. The legacy 3D viewer remains accessible with ?classic. README includes a browser-captured GIF, study table, architecture diagram, limitations and run instructions. See EXPERIMENTS.md for the example's 70 simulated passengers and the reset-window caveat.

Independent review checked all 51 arrivals against the CSV and verified rider conservation. Clarified the difference between forecasts recorded at departure and later updates. The comparison data reproduced byte for byte. After the README check was added, 376 Python tests passed with disposable PostgreSQL. TypeScript, lint, format checks, 15 frontend tests, the production and static builds, 20 live browser tests and three Pages tests passed. The latter covered the legacy viewer and the comparison at 390 and 1280 pixels without backend requests. The large Three.js chunk warning remains. The comparison route does not fetch the 3D bundle. A separate single-file copy was checked by loading its HTML contents in offline Chromium because direct file navigation was blocked.

Study scripts/pages_comparison.py, web/Comparison.tsx, tests/test_pages_comparison.py and e2e/pages.spec.ts. Why interpolate only between recorded events? Why weight boarding waits by passenger count? Why can a forecast saved at departure differ from the chart at arrival? Exercise — add a test seeking back across a five-minute boundary and verifying the earlier probabilities. Compact event tracks save bandwidth at the cost of reconstructing state on seek. Next task is release verification after authorization, using Sol Medium. No optional assistant or new hosting was activated.

# Recurring rush study • Phase 5

Protocol 7cc8ea5, validation correction 75417c3 and paired runner 015c699 on local main. Ten seeds, 700 daily runs and 44,564 simulated passengers per policy. Forecast-based parking reduced mean wait versus staying put at a cost in empty travel. No clear whole-day advantage over weekly parking. See EXPERIMENTS.md for the shifted exit gain, morning regression and extreme validation errors. Keep automatic model selection disabled.

A validation overflow reproduced on seed 44. A regression test now rejects invalid predictions without discarding the other candidate. Restarted the study with bounded inference threads and shorter live prefix sums. Independent review checked chronology and interval arithmetic. Added a left-limit cutoff test and rejected incorrect window counts even if every policy agrees. Verified the seed 42 CSV digest, recalculated 240 intervals independently and reproduced all three result files byte for byte from stored seed records. The full check passed with PostgreSQL, 374 Python tests, type checking, 15 frontend tests, production build and 20 browser tests. The existing bundle-size warning remains. Repeated all 374 Python tests after the final summary validation edit. No public changes.

Study scripts/rush_study.py and tests/test_rush_study.py. Why pair by seed? Why can mean wait improve while p95 barely changes? How does the oracle differ from an achievable service guarantee? Exercise — recompute one exit interval from seeds.json and compare with paired.csv. Trade-off — serving calls sooner required more empty travel. Next after approval is Phase 6 with Sol High for static replay and presentation.

# Recurring rush study • Phase 4

Headless forecast-driven fleet placement committed locally on main at 2018356. Study scripts/rush_live.py, floorcast/forecast.py, floorcast/parking.py, floorcast/simulation.py and tests/test_placement.py. The controller uses completed bins and minimizes expected nearest-car distance. Two runs printed identical logs with 51 synthetic calls and 22 parking starts. A controlled test reached L5 five seconds early. In the trained example the first L5 move began at 18:00. See EXPERIMENTS.md. Performance remains unproven.

Independent review found no future calls in predictor features. It identified a pause in reviews during cooldown, reproduced and fixed with a regression test. A full-coverage requirement remains. Any censored minute disables the predictor for the remaining study run. Nine new tests passed. Final bash scripts/check.sh passed with 367 Python tests including disposable PostgreSQL, TypeScript, 15 frontend tests, production build and 20 browser tests. Vite retains the large chunk warning. No push, deployment or UI change.

Interview questions — Why can the most popular floor differ from the weighted median? How does a moving car's reservation affect the fleet optimum? Which event takes priority when a real call arrives at the departure deadline? Exercise — extend the median fixture with a third lift and check coverage against all legal placements. Exact search is transparent for the small office and expensive for larger fleets. Next after approval is Phase 5 paired evaluation, with Astra 6.3 Medium recommended for study design and Sol High for implementation.

# Recurring rush study • Phase 3

Offline forecasting committed locally on main at 778676b. Study scripts/rush_forecast.py and tests/test_rush_forecast.py. The selected Poisson booster won on simulated week 11 and on top-floor hits in week 12. Demand-v2 had lower count errors after the shift. See EXPERIMENTS.md for the full table, assumptions and outlier. No inference about passenger wait or field performance follows.

Ran scripts/setup.sh, repeated the forecast study with identical scores and ran scripts/check.sh. Initial lint failed on imports and passed after cleanup. Independent review identified unordered forecast requests and ambiguous overlapping target counts. Reproduced the ordering defect in a failing test, guarded both online chronology and uniform training history and clarified the output column. Final checks passed with disposable PostgreSQL, 358 Python tests, type checking, 15 frontend tests, production build and 20 browser tests. Vite still warns about large chunks. No publication or deployment.

Interview questions — Why use Poisson loss for call counts? How can a later lead accidentally observe future calls? How can top-floor ranking improve while RMSE worsens? Exercise — compute MAE separately for the three lead times without changing selection. Sharing trees across horizons saves training work but may obscure errors specific to the longest lead. Next after approval is Phase 4 placement, with Astra 6.3 Medium recommended for optimization and Sol High for integration.

# Recurring rush study • Phase 2

Seeded fixture and generator committed at 0a30fe8. The synthetic office has ten floors and two cars. Seed 42 generated 21,148 calls representing 27,239 passengers. Re-running the CLI reproduced the CSV and scenario byte for byte. Seed 43 produced different calls. The median late-afternoon L5-to-L0 call moved from 18:07:48 in week 11 to 17:13:39.5 in week 12. See data/README.md for modeled traffic, date boundaries and assumptions.

All 351 Python tests passed with disposable PostgreSQL. TypeScript, 15 frontend tests, the production build and all 20 live browser tests passed. Independent review reproduced the CSV and split totals. The normal test week includes a holiday and event that the shifted week lacks. A comparison of those weeks cannot isolate the effect of the rush shift.

Study scripts/make_dataset.py and tests/test_make_dataset.py. Why split by time? Why hold the traffic fixed across policies? How does a Poisson stream produce variable counts? Exercise — regenerate two seeds and compare their daily call counts. A seeded fixture gives reproducible inputs at the cost of relying on its synthetic assumptions.

Phase 3 starts after approval. Use Sol High for implementation and Astra 6.3 Medium for the leakage review. Follow docs/HANDOVER.md for the exact next task.

# Recurring rush study • Phase 1

**Problem and changes** A regular rush triggered global resets and short decay erased earlier observations. The conservative arrival gate could eliminate a useful moderate rate. Two tests failed on the previous implementation. Commit 0d6a153 introduced independent opt-in demand-v2 and horizon-v2 settings, five-minute weekday and weekend profiles, four-week default decay, persistent drift checks and a Gamma–Poisson arrival probability. See docs/THEORY.md and docs/EXPERIMENTS.md for derivation and reproducible validation. The dashboard now exposes both settings.

**Review** Independent review reproduced an unseen-slot hold on the first day and false drift when historical origin counts were mixed with observed rates. Both tests failed before the fixes. Sparse slots now use contiguous recent observations for rates. The drift comparison excludes imported origins. A separate review confirmed both fixes and the corrected editor half-life limit.

**Measured outcomes** In a continuous synthetic fortnight, v1 predicted 10.04% L5 and v2 predicted 90.02% against the simulated 90.91%. The number of drift alerts fell from 27 to zero. The separate 0.8 calls/minute fixture produced a hold in horizon-v1 and a move to L5 in horizon-v2. A live forecaster and an independent simulator trace exercised both components. The expected benefit is a model estimate. Measured wait and empty-travel differences remain open. The regular daily test omits rush jitter and schedule changes.

**Learning** Study floorcast/learning.py, floorcast/parking.py and tests/test_recurring.py. Why compare the same local time on different days? How does uncertainty in the rate differ from randomness in the count? How does omitting legacy version keys preserve replay hashes? Exercise — introduce one missed monitoring block between two anomalous days and explain the alert outcome. The trade-off is slower reaction to genuine schedule changes in exchange for retaining regular patterns.

**Checks** Local main at 0d6a153 and b76fdd8. scripts/check.sh passed locks, Ruff, Python, TypeScript, 15 frontend tests and the build with a chunk-size warning. The final Python run after adding the simulator case passed 348 tests with disposable PostgreSQL. The first browser run passed the existing 19 tests. The new test timed out because its exact label selector missed the Mode dropdown. It passed in isolation after switching to the accessible combobox name. TypeScript passed again. All 45 archived matched-office runs reproduced their settings, event hashes, traffic hashes and metrics. The original Pages replay JSON matched byte for byte. No fresh Pages deployment or remote CI run.

**Next** Await approval for Phase 2. Use Sol Medium for the seeded 12-week synthetic CSV generator and its tests. The last two weeks stay reserved for future evaluation.

# Live backend check after publication

Published main at cab777c. GitHub CI and the public Pages replay verification passed. Started the existing FastAPI server on loopback and exercised it in Chromium. An edited two-car building accepted new hall calls in opposite directions. Both cars carried two passengers, all four exited, and the archive recorded the run. Used a disposable SQLite file for the Cloud test. No application code changed.

Render and Neon still return HTTP 403 through the Cloud proxy. There are no connected provider credentials. Resume the free-tier rollout with Sol High once access is available. See CLOUD.md for the production launcher and TLS requirements.

# Live deployment preparation

**Local production rehearsal passed on main at b171adf. External rollout pending.** The prior backup test shared PostgreSQL roles between two databases. The new test shuts down the original cluster and recovers two occupied cars and an independent paused run on another cluster. See scripts/check-staging.sh, scripts/check-staging.mjs and CLOUD.md. Independent review led to separate password files and an explicit shutdown acknowledgement.

**Verification** scripts/check.sh passed lock and static checks, 336 Python tests with PostgreSQL, TypeScript, 15 frontend tests, production build and 19 live browser tests. The browser suite included phone transfer. A separate clean source export passed scripts/build-hosted.sh and the two-cluster drill. Vite still reports a large chunk. No provider operations, remote CI, public deployment or field collection.

**Interview practice** Why recreate roles before restoring a database? What does stopping the source prove? Why pause virtual time across an outage? Exercise — add an assertion that each restored elevator retains its pre-shutdown passenger group. Logical dumps are portable but recovery time increases with archive size.

**Next** Use Sol High for an approved private staging target. Confirm host, database, proxy trust, quotas and publication approval. Keep research selection disabled.

# Final engineering audit

**Local audit complete.** Reviewed main at 50ed05c with independent review. Fixed stale archived time on configuration replacement (530aaf6), incomplete validation of paired maintenance evidence (4a762c5) and competing 3D rendering in the cross-device test (61ea991). See RESEARCH_AUDIT.md for evidence, limitations and reproduction details. No remote publication.

**Validation** 336 Python tests with PostgreSQL and 15 frontend tests passed. Live browser suite passed 18/19 initially. The isolated phone transfer test passed three consecutive times after the desktop switched to 2D. The complete browser suite was not repeated after that test-only change. The staging backup and restore drill passed. The office replay matched 45 runs. Checks of 820 stored service outcomes and 120 synthetic calibration trials found no change to reported conclusions.

**Study** Read floorcast/api.py, scripts/validate_research.py and the associated tests in tests/test_session_lifecycle.py and tests/test_research_metrics.py. Why is the request instant a checkpoint boundary? How can missing controls distort a paired estimate? What does a same-cluster restore leave untested? Exercise — extend the configuration test with a switch before completion and verify the old clock and replaced state. Trade-off — an extra checkpoint protects history but synchronous database latency can delay other sessions.

**Next** Sol High for deployment preparation on an approved host. Review CLOUD.md, check remote divergence and distinguish Pages publication from interactive service rollout. Retain the field validation gate.

# Correction Phase 12 • final presentation

**Complete locally on main at e319553.** The project needed a reproducible walkthrough that separates observed simulation behavior from prospective field claims. The 12-slide portable deck includes a dashboard capture, a two-car shared pickup, architecture and decision diagrams, comparative results and limitations. See docs/presentation/README.md for speaker notes and build commands.

**Verification** scripts/check.sh passed lock, lint, formatting, 329 Python tests with PostgreSQL, TypeScript, 15 frontend tests, production build and all 19 live browser tests. Reproduced the Pages frames byte for byte. The initial browser file navigation was blocked so Playwright now loads the generated HTML contents directly. The layout check caught cover overflow. Visual inspection caught a premature dashboard capture. Fixed both and verified 12 PDF pages, offline loading, navigation and replay controls. Independent review verified numerical results and corrected the description of the reverse-move penalty. No fresh benchmark runs, remote CI or deployment.

**Interview practice** Why does a paired comparison use the same arrivals? What can zero parking moves establish? Why can a forecast improve without reducing waits? Exercise — use the Phase 5 table to explain the difference between the horizon and adaptive confidence intervals. Trade-off — the portable replay preserves a specific experiment but cannot answer new interactive requests.

**Next** Rehearse the six-minute talk. Field validation and external hosting remain pending. Use Sol High for field work and Astra 6.3 Medium for statistical review when authorized data become available.

# Correction Phase 11 • field validation

**Collection workflow ready on main. Real-world validation blocked.** No authorized, de-identified hall calls or independent uptime were available. No field metrics, service improvements or automatic model selection are claimed. Phase 12 remains separate. Source changes 35df1a5 and 234d30c precede this local documentation checkpoint.

**Problem and solution** The offline workflow depended on manual comparison after evaluation. Duplicate manifest keys could silently change the timezone or window duration. Two regression cases and the new CLI test failed before implementation. The optional --require-preflight gate recomputes the report using the buffered inputs and rejects mismatch before scoring. Both JSON inputs reject duplicate fields. The evaluator, historical splits and legacy CLI remain available. Independent review verified changed CSV rejection and identified the clean-checkout assumption now in FIELD_STUDY.md.

**Validation** 30 focused calibration and field tests passed. The first full Python run had 327 passes and one immediate PostgreSQL restart failure. A fresh run passed 328 tests. A separate reproduction failed once in 150 opens. Added a failing contention regression, then one bounded retry. The final Python run passed all 329 tests including PostgreSQL, all 150 immediate opens succeeded locally and 11 targeted database and fault tests passed. Independent review confirmed persistent writer exclusion. A longer disconnect can still require a new startup attempt.

**Integration** Lockfile, Ruff, formatting, TypeScript, 15 frontend tests and production build passed. The live suite passed 18 of 19 on the full run. The phone transfer test timed out at the editor click and then passed twice in isolation with unchanged settings. Timing sensitivity remains unresolved. The local hosted HTTPS, WSS, PostgreSQL and controls check passed. The Pages build and one static browser test passed. Remote CI and deployment were not run.

**Learning** Study scripts/calibrate.py, floorcast/calibration_input.py, tests/test_field_study.py and floorcast/postgres.py. Why does missing uptime differ from zero calls? Why use the same immutable bytes for validation and scoring? How does a session lock prevent concurrent writers during restart? Exercise — modify only the uptime offset representation in a synthetic fixture while preserving the same instant and predict the verification result. Exact byte matching improves traceability at the cost of repeating review for harmless edits.

**Next** Use Sol High for the private seven-week protocol in FIELD_STUDY.md and Astra 6.3 Medium for statistical review when observations exist. Freeze the window plan before inspecting outcomes. Phase 12 presentation can use synthetic evidence alone if separately authorized.

# Correction Phase 10 • production engineering and cloud readiness

**Local engineering complete on main. External deployment pending authorization.** Session fixes 39173d6 and backup rehearsal 5a76506. Orderly shutdown now preserves active clocks. Independent review identified two more regressions. Silent completion could stay archived as running and archive requests did not renew the idle timeout. Each issue failed a regression test before correction. A first full run showed one extra cursor increment during shutdown. Removed the increment and retained the original recovery assertion.

**Validation** Final scripts/check.sh passed dependency lock, Ruff, formatting, 325 Python tests including disposable PostgreSQL 16.2, TypeScript, 15 frontend tests, production build and 19 live browser tests. Local scripts/check-hosted.sh passed HTTPS, WSS, PostgreSQL and controls. scripts/build-pages.sh and one Pages browser test passed. scripts/build-hosted.sh built a separate production environment. scripts/check-staging.sh passed with the final backend, PostgreSQL 17.12 and Nginx 1.26.3. No final failures or skips. Vite warns about chunk size. Remote CI and external deployment were not run.

**Evidence** See CLOUD.md and EXPERIMENTS.md. Two isolated browser sessions and a saved v5 report survived logical restoration with source connections disabled. This was local recovery on the same cluster. Four forced sequential saves with 10 ms added per response chunk had a 56.05 ms median, above the ticker interval. Production scaling, provider sleep, separate-cluster recovery, certificates and actual hosting costs remain unverified. No infrastructure was provisioned.

**Learning checkpoint** Study floorcast/api.py, tests/test_session_lifecycle.py and scripts/check-staging.mjs. Why checkpoint quiet completion separately? Why is a session cap different from sustained capacity? How does disabling the original database strengthen a restore test? Exercise — add a third paused browser to the rehearsal and verify its archive remains isolated. Synchronous writes simplify ordering but can delay other clients.

**Next** Phase 11 field validation with Sol High when authorized. No authorized building observations or monitoring logs were available. Start with HANDOVER.md and docs/FIELD_STUDY.md. Independent statistical review is appropriate before any real-world claims.

# Correction Phase 9 • research and performance benchmarking

**Complete locally on main** in 868dff5 and 232fe57 plus this checkpoint. A regression showed that starvation comparisons could favor rejection. New v5 reports condition service comparisons on equal served counts per call. Independent review identified late direct trial arrivals that polluted the backlog. Boundary tests reproduced and verified the fix. The mobile dashboard and CSV expose occupied travel, floor fairness and cutoff counts. Historical reports retain old behavior.

**Validation** scripts/check.sh passed locks, Ruff, formatting, 314 Python tests, TypeScript, 15 frontend tests, production build and 19 live browser tests. After the boundary and compact-report tests, the full Python suite passed 318 tests with PostgreSQL and Ruff passed again. Local scripts/check-hosted.sh passed HTTPS, WSS, PostgreSQL and controls. scripts/build-pages.sh and the Pages browser test passed. No outstanding failures or skips. Vite still warns about chunk size. Remote CI and deployment were not run.

**Evidence** All 820 runs matched the archived input and event hashes and old metrics. Reconstructed cutoff counts and worst-floor means matched every run. An additional CLI replay reproduced all 160 steady runs. See EXPERIMENTS.md for intervals and limitations. LOOK helped in congestion. The tiny irregular adaptive gain and zero horizon gains do not justify automatic switching. No energy or field claims.

**Learning checkpoint** Trace summarize and compare in floorcast/benchmark_metrics.py and the cases in tests/test_research_metrics.py. Why match served counts per request? Why distinguish waiting from riding at cutoff? Why use one paired difference per seed instead of treating passengers as independent? Exercise — add a case with an exit exactly at the cutoff and check throughput and remaining passengers. Matched-cohort comparisons improve interpretability but can discard hard cases, so always show eligible pairs and unserved counts.

**Next** Phase 10 production engineering with Sol High after authorization. Start with the local deployment and recovery checks in HANDOVER.md. Use one primary agent and seek independent review for critical security or concurrency findings.

# Correction Phase 8 • maintenance and virtual sensors

**Complete locally on main** in 69adf49 and 816ff0e plus this checkpoint. Three headless regressions failed before correction. Immediate controls could remain queued when the fleet was idle. An earlier diagnostic in the same tick could invalidate restoration or fault confirmation. Independent review found the confirmation case. The simulator now processes due work and checks current alerts at execution. The dashboard labels blocked restoration.

**Validation** scripts/check.sh passed lock, Ruff, formatting, 307 Python tests, TypeScript, 15 frontend tests, production build and 19 live browser tests. After adding two sensor audit cases, all 309 Python tests passed with PostgreSQL and Ruff checks passed. All 100 additional paired stress scenarios passed conservation and deterministic replay checks with withdrawal and delayed sensors. Local scripts/check-hosted.sh passed HTTPS, WSS, PostgreSQL and controls. scripts/build-pages.sh and the Pages browser test passed. No outstanding failures or skips. Vite warns about chunk size. No external deployment or remote CI.

**Measured results** SQLite and PostgreSQL restored in-flight sensor packets while two passenger groups drained under confirmed faults. scripts.compare_sensors ran and scripts.audit_sensors reproduced byte-for-byte across nine synthetic trials. At 20% simulated channel loss, fusion returned 894 of 900 estimates with 0.092 riders mean absolute error on available readings. All channels abstained under complete loss. See EXPERIMENTS.md for fixed masses, coverage, limitations and the negative comparison to weight on accuracy.

**Learning checkpoint** Read floorcast/simulation.py, floorcast/sensors.py and tests/test_fault_recovery.py. Why check faults at command execution as well as submission? Why score a packet against its acquisition time? Why report missing estimates alongside accuracy? Exercise — add a cargo-heavy cycle to a separate sensor study and compare weight and fusion on identical available samples. Conservative fallback maintains service during telemetry loss but can route a more distant eligible car.

**Next** Phase 9 research benchmarking with Sol Medium after authorization. Start with the metric and cohort audit in HANDOVER.md. One primary agent with independent statistical review as needed.

# Correction Phase 7 • predictive positioning

**Complete locally on main** in a0237d9 plus this checkpoint. Missing uncertainty or inconsistent readiness could authorize empty movement on constructed inputs. The planner now holds for these inputs and for duplicated or excessive origin probability. The audit records forecast, coverage and cost decisions without changing event text. Independent review caught a replay mismatch when an unrelated policy enabled sensors. The audit now normalizes its policy list before simulation and distinguishes timer or movement cancellation counts from planner evaluations.

**Validation** scripts/check.sh passed lock, Ruff, formatting, 297 Python tests, TypeScript, 15 frontend tests, production build and 19 live browser tests. Following review, Ruff, formatting and all 300 Python tests passed with PostgreSQL. Local check-hosted.sh passed HTTPS, WSS, PostgreSQL and controls. build-pages.sh and the Pages browser test passed. No outstanding failures or skips. Vite warns about chunk size. No public deployment or remote CI.

**Research** scripts/audit_parking.py reproduced all 220 runs on a second pass after normalizing the cancellation label. The 210 previously archived runs matched traffic, events and metrics. At 90 seconds the office horizon policy moved four times, with mean wait down 16 ms and worst-origin mean up 258 ms. Both paired intervals include zero. At 180 seconds no office timer reached evaluation. The five longer studies reached 17,933 evaluations without a move. See EXPERIMENTS.md for counts and limits. Retain the baseline.

**Learning checkpoint** Study choose_horizon in floorcast/parking.py and tests/test_parking.py. How can a positive rate yield zero conservative demand? Why count timer cancellations separately from evaluations? Why might average wait and worst-floor service disagree? Exercise — construct a two-car coverage example where the second car removes all benefit from the first move. Longer observation limits speculative movement but may eliminate opportunities to act.

**Next** Phase 8 maintenance and virtual sensors with Sol High after authorization. Begin with HANDOVER.md. Use independent review for critical transitions.

# Correction Phase 6 • adaptive demand prediction

**Complete locally on main** in 04ec98e and ac07edd. Three regression cases reproduced acceptance of out-of-order calls, coverage and clock advances in one minute. The forecast now enforces nondecreasing time, allowing simultaneous observations. Independent review found an offline clock-only checkpoint mismatch. Reproduced on SQLite and verified the fix on SQLite and PostgreSQL. The fix prevents new mismatches and does not repair previously stale records.

**Validation** scripts/check.sh passed the dependency lock, Ruff, formatting, 288 Python tests, TypeScript, 15 frontend tests, production build and 19 live browser tests. After the recovery change the full Python suite passed 290 tests with disposable PostgreSQL and Ruff passed again. Local check-hosted.sh passed HTTPS, WSS, PostgreSQL and controls. build-pages.sh and the Pages Playwright test passed. No outstanding failures or skips. Vite still warns about chunk size. No external deployment or remote CI.

**Results** scripts.validate_horizons reproduced byte-for-byte. scripts.calibrate --stress reproduced all four original conditions plus two calibration outages across 20 seeds each. All six condition reports matched on rerun. Tests perturb the final block independently at each horizon and check frozen selection, calibration and prediction via signed bias. See EXPERIMENTS.md for measured errors and coverage. No automatic switching or field claims.

**Learning checkpoint** Read floorcast/calibration.py and scripts/calibrate.py. Why freeze selection before calibration? Why can missing recording time change both the interval radius and the predictor? How can wider intervals conceal poor precision? Exercise — mask the last hour of calibration instead of the second in a separate study and compare weekly fallback timing. A wider interval can cover more targets but give the controller less useful information.

**Next** Phase 7 predictive positioning with Astra 6.3 Medium after authorization. Begin with the matched parking decision audit in HANDOVER.md. Use one primary agent and request independent review for critical scheduling changes.

# Correction Phase 5 • multi-elevator scheduling

**Complete locally on main** at d10cc40 plus this study checkpoint. Benchmark requests dropped explicit mass. A 180 kg passenger was incorrectly assigned to a 100 kg car under four policies. The corrected adapter selects the eligible 300 kg car. Existing dispatch logic passed split-party ownership, withdrawal and restricted aging tests. Version 4 reports and CSV expose policy settings. The dashboard supports matched shared-cabin parking studies. Independent review found misleading sensor wording during degraded service. The UI now distinguishes configured dispatch from telemetry fallback.

**Validation** bash scripts/check.sh passed lock, Ruff, formatting, 280 Python tests with PostgreSQL, TypeScript, 15 frontend tests, production build and 19 live browser tests. Local check-hosted.sh passed HTTPS, WSS, PostgreSQL and controls. build-pages.sh and one Pages browser test passed. After final wording and type changes, TypeScript, frontend tests, build and the mobile benchmark test passed again. No outstanding failures or skips. Vite warns about chunk size. External CI and deployment were not run.

**Study** Replay docs/studies/fleet-office.json as documented in EXPERIMENTS.md. All 45 run summaries, event and demand digests and paired comparisons matched. Adaptive minus collective averaged −0.099 seconds with 95% interval [−0.233, 0.036]. Retain the baseline. This study does not resolve field generalization or fairness under sustained overload.

**Learning checkpoint** Trace trial in floorcast/benchmarks.py and the withdrawal test in tests/test_fleet_study.py. Why must a released pickup lose its owner before reassignment? Why can aging fail to bound waiting time? Why pair seeds and hold cabin sharing constant? Exercise — add a matched LOOK versus SCAN comparison and assert only terminal sweep changes. Preserving historic policy bundles enables replay but complicates causal attribution.

**Next** Phase 6, adaptive prediction with Astra 6.3 Medium after authorization. Start with chronological leakage and coverage tests in HANDOVER.md. One primary agent is sufficient initially.

# Correction Phase 4 • data engineering

**Complete locally on main.** Backend 97555bc and archive UI 6780441. The previous importer silently accepted malformed offsets, discarded excess fractional seconds or repeated JSON fields, and inferred direction from invalid values. Regression tests reproduced each issue. Explicit version selection now reconstructs earlier cumulative snapshots for the archive, history, filtered exports and study bundles. Independent review identified a filter reset after append. A mobile test reproduced it and verified the correction.

**Validation** The final bash scripts/check.sh passed dependency lock, Ruff, formatting, 266 Python tests including SQLite and PostgreSQL, TypeScript, 15 frontend tests, production build and 19 live browser tests. Local bash scripts/check-hosted.sh verified HTTPS, WSS and PostgreSQL. bash scripts/build-pages.sh and the Pages Playwright configuration passed one static replay test. No final failures or skips. Vite still warns about chunk size. See EXPERIMENTS.md for the generated fixtures and coverage evidence.

**Limits** The importer accepts 2,000 rows and 1 MiB per upload. A larger cumulative export needs splitting for re-import. Existing stored observations retain their original normalized values. No new field data or external deployment.

**Study** Follow the preview and commit path in floorcast/datasets.py and version filtering in floorcast/archive_api.py. Cumulative versions avoid copying every row for each snapshot and require a consistent version across all reads.

1. Why can timestamp rounding conceal a conflicting event?
2. What changes between preview and commit invalidate a confirmation?
3. Why does an empty minute require independent uptime evidence?

**Exercise** Append a third batch, fetch version 2 one row per page and compare its ordered IDs with a single unfiltered version 2 read.

**Next** Phase 5 multi-elevator scheduling with Astra Medium for review. Start with effective policy and engine comparisons in HANDOVER.md.

# Correction Phase 3 • configurable buildings

**Complete locally on main.** Backend and preset tests a369ec3, editor and browser checks e5087af. The live editor blocked reapplying seven valid fractional values in an imported hospital scenario. Continuous inputs now follow schema bounds. Independent review identified a second issue where selecting Manual hid invalid fields. Export now checks the complete draft with the server before download.

**Validation** All seven presets passed JSON round trips and manual, automatic and hybrid checks. Across 20 seeds per preset, 560 policy comparisons preserved identical demand. See EXPERIMENTS.md for counts and restricted residential access. A browser selector initially timed out. Using the Mode combobox by accessible role resolved it. The final bash scripts/check.sh passed lock, lint, formatting, 262 Python tests with PostgreSQL, TypeScript, 15 frontend tests, build and 19 browser tests. Local bash scripts/check-hosted.sh passed HTTPS, WSS and PostgreSQL. bash scripts/build-pages.sh and the Pages Playwright configuration passed one replay test. No final skips or failures. Vite still warns about chunk size.

**Limits and trade-off** Reusing server validation requires connectivity for draft download. Starting a run additionally checks the request cap and referenced history in the receiving session. The public Pages recording has playback controls only. No Phase 3 deployment.

**Study** Compare floorcast/config.py with web/ScenarioEditor.tsx and e2e/configuration.spec.ts.

1. Why can an API-valid number block browser form submission?
2. How can switching modes hide invalid configuration fields?
3. Why must a dispatch policy comparison preserve the complete passenger sequence?

**Exercise** Change the hospital start time by one hour at fixed seed, compare generated requests and explain the schedule boundary. Then change only the dispatcher and check for equality.

**Next** Phase 4 data engineering with Sol Medium after authorization. Check dataset identity, provenance, observation coverage and recovery across import formats. No specialist required by default.

# Correction Phase 2 • multi-car visualization

**Complete locally on main.** Trace ef12d3f, rendering cab099f, Pages 323e61f. The local build shows two elevators and five passengers in a six-level building. Public Pages deployment verified at 738ad3f. The static version accepts playback and camera controls only. A backend is required to change demand.

**Corrections** A measured 0.07-floor center offset came from placing a shorter cabin against the bottom of the floor band. Align cabin and floor centers. Independent review also identified shared mutable floor counters in the initial export. Copy each floor before storing a frame. No changes to the dispatch algorithm or car travel timing.

**Validation** Initial regressions exposed the displacement and leaked counts. One browser run also failed on signed zero and an obsolete CSS bottom-edge assertion. Compare actual centers against rendered floor rows within 0.005 floors. Final bash scripts/check.sh passed lock checks, Ruff, 253 Python tests with PostgreSQL, TypeScript, 15 frontend tests, build and 18 live-app browser tests. The controlled two-car reconnect uses recorded snapshots. A separate test exercises actual live recovery. Local bash scripts/check-hosted.sh passed HTTPS, WSS and PostgreSQL. bash scripts/build-pages.sh and the Pages Playwright configuration passed one browser test without API calls or sockets. No final skips or failures. The Three.js chunk warning remains. The standalone HTML was tested in offline Chromium through a local Playwright response because the managed browser blocked file URLs. Its embedded replay matches the Pages build.

**Study** Read scripts/pages_replay.py, floorcast/viewer.py, web/Blueprint.tsx and e2e/motion.spec.ts. Storing 221 snapshots increases download size but allows direct playback without a second dispatcher.

1. How do you reconstruct cabin position from a landing, target and interval?
2. Why can a snapshot change after capture when its containing list is new?
3. Why compare physical coordinates instead of CSS offsets?

**Exercise** Derive both positions at 4.5 seconds, then add a browser assertion. Use EXPERIMENTS.md for assumptions.

**Next** Phase 3 with Sol Medium after authorization. Verify existing building presets and configuration round trips. No specialist needed by default.

# Correction Phase 1 • deterministic simulation and passenger accounting

**Complete locally.** bash scripts/check.sh passed lock and Ruff checks, 252 Python tests, TypeScript, 15 frontend tests, production build and 17 live browser tests. bash scripts/check-hosted.sh passed HTTPS, WSS and PostgreSQL controls locally. bash scripts/build-pages.sh and the Pages Playwright configuration passed one static playback test. No final failures or skips. Vite still warns about chunk size.

**Scope** Local main, backend 176043b and inspector 8dc478f following 6d6f277. Existing shared-car simulation preserved. No scheduling, motion, admission, model, replay event or storage changes. No external publication.

**Problem and correction** Splits inflated the displayed call count and the last assignment or rejection could overwrite an earlier explanation. Manifest v3 records evidence at boarding, reconciles transfers independently and filters people by actual service. The inspector retains parent identities and labels unavailable evidence in older reports. Versions 1 and 2 retain their historical output. Independent review found a group attribution error and gaps in rejecting malformed transfers. Regression tests reproduced these before correction.

**Evidence** Withdrawal seed 61201 yielded 421 calls and 422 served portions in both tested arms. The v2 archived runs and the v3 runs without added explanation fields matched. In a separate check all 100 generated scenarios replayed identically and conserved passengers. SQLite and disposable PostgreSQL recovered splits both while waiting and after partial delivery. See EXPERIMENTS.md for commands and limitations.

**Learning checkpoint** Study floorcast/benchmark_metrics.py, tests/test_accounting.py, tests/test_collective.py and web/RunDetails.tsx. Preserving per-boarding evidence costs additional report space but makes a split auditable without replaying dispatch.

1. Why can a request have more than one valid assignment without double service?
2. Why check conservation after each event when the final totals agree?
3. Why does a delayed sensor packet sometimes disagree with the current car occupancy?
4. Which fields can a legacy replay recover without the original event stream?

**Exercise** Compute the weighted wait for auto-265. Then change the example so E2 rejects its rider. Which denominator changes and which counts remain constant?

**Next** Phase 2 with Sol High after authorization. Verify both renderers against a two-car server trace through pause and reconnect. No specialist required by default. See HANDOVER.md. Largest-car admission limits remain. No field-data or provider claims.

# Live deployment and recovery rehearsal

**Status** Partially complete on local main. The isolated deployment drill at bf2a1b6 passed. The current cloud network blocked both provider API requests with HTTP 403. No provider credentials were present in the workspace. External publication and service provisioning remain pending. No paid resources were activated.

**Validation** The launcher ran behind Nginx with PostgreSQL TLS. A fresh worker recovered the interrupted trip after backup restore and wrote its completion. Independent review identified inherited process IDs, incomplete startup checks and ambiguity about which database the new worker read. The drill now initializes its own process IDs, checks both processes, requires a verified application connection with the writer lock and disables source connections before recovery. See CLOUD.md and EXPERIMENTS.md. The full check passed 236 Python tests with PostgreSQL, 13 frontend tests and 17 live browser tests. Lock, Ruff, TypeScript, builds, HTTPS/WSS and one static Pages test passed. No failures or skips in the final suite. The existing bundle size warning remains.

**Study** Follow scripts/check-staging.sh from server startup through pg_restore, then inspect the snapshot comparison in scripts/check-staging.mjs.

1. How could a restore test accidentally read from its original database?
2. Why verify the writer lock and a new write in addition to comparing snapshots?
3. What does a same-cluster restore leave untested in a provider outage?

**Exercise** In an isolated test copy, point the second launch at the disabled source and confirm the rehearsal fails. **Trade-off** Local rehearsals are repeatable and inexpensive but cannot validate provider routing, recovery times or backup retention.

**Next** Use Sol High for approved external staging with provider access, then Astra Medium for an independent security and recovery review. Use git log -1 --oneline -- docs/PROGRESS.md for the documentation commit.

---

# Cloud deployment preparation and backend performance

**Status** Validated locally on main. Storage and profiler at b9ff4f7, hosting scripts and browser transfer at 9d21670. No external publication, database provisioning or paid services. See CLOUD.md for deployment prerequisites.

**Changes** Reduced a clock-only PostgreSQL checkpoint to a single guarded statement. Regression tests reproduced a stale clock overwriting newer time, and independent review found an old viewer could modify a replaced run. Writes and replacements now verify the latest run, saved time and cursor. Configuration revisions cannot be silently reused for different content. The production launcher checks environment settings, proxy trust and network database certificate mode. The two-browser test transfers a draft configuration and verifies separate archives.

**Validation** The full check with a disposable PostgreSQL server passed 235 Python, 13 frontend and 17 browser tests. After the additional stale replacement regression, the complete Python rerun passed 236 with zero skips. Ruff checks passed. Both builds, local HTTPS/WSS and one Pages test passed. A separate production build excluded Python development dependencies. Two successive launcher processes on loopback with a simulated trusted proxy header verified unauthenticated rejection, authenticated dashboard access, secure cookie and exact snapshot recovery after restarting. A network database URL lacking verify-full was rejected before connecting. The Vite chunk warning remains.

**Study** Read floorcast/storage.py, scripts/profile_checkpoints.py and tests/test_postgres.py. See EXPERIMENTS.md for workload limits.

1. What does comparing saved time catch when the event cursor is unchanged?
2. Why can a single guarded UPDATE replace an explicit transaction for some saves?
3. How could proxy trust affect secure cookies and origin validation?
4. Why can two devices have the same building and distinct private histories?

**Exercise** Change the local profiler's delay to 5 ms and predict how batch latency changes with four sessions. Compare measured p95 and median.

**Trade-off** Fewer network exchanges reduce blocking, but the single synchronous writer still serializes viewers. Clock-only measurements do not establish production throughput.

**Next** Sol High for approved hosting verification, Astra Medium for independent recovery and access review. A real deployment still requires an approved host, direct PostgreSQL with verified TLS, trusted proxy settings and a backup policy.

---

# Field data collection and validation

**Status** Collection and preflight tooling completed on local main at 6ce5c70. Real-world evaluation is blocked on de-identified hall calls with independent uptime records. The owner confirmed no building logs are available yet. No deployment, model change, PR or paid infrastructure.

**Implementation** Study ZIP captures an unfiltered dataset, original building revision, import version and content digests. The offline CLI accepts independent monitoring periods and checks complete observation blocks at 1, 5 and 15 minutes before running any forecasts. Start with FIELD_STUDY.md and floorcast/field_study.py, then trace the archive through floorcast/calibration_input.py and tests/test_field_study.py.

**Review and validation** The independent review reproduced date misalignment passing preflight, unchecked archive metadata and timestamp normalization overclaiming uptime. Added regression tests and corrected all three. Also checked the import ledger against exported rows. Full scripts/check.sh with disposable PostgreSQL passed 233 Python tests, 13 frontend tests, 16 browser tests, lock checks, lint, format checks, TypeScript and production build. Local hosted HTTPS/WSS, Pages build and one replay test passed. No final skips or failures. Existing Vite chunk warnings remain. Seven generated imports passed both CLI paths. All 80 synthetic studies reproduced. See EXPERIMENTS.md.

**Interview checkpoint**

1. Why can a row count agree with an archive while the original recording is incomplete?
2. How can a one-second outage bias an estimate of the demand rate?
3. Why pin a dataset version before exporting, and what can a checksum verify?
4. Why does the preflight avoid showing held-out prediction errors?

**Exercise** Split a monitoring interval at the half-minute mark and add a one-second gap. Predict how many 1, 5 and 15 minute blocks become unavailable, then extend the interval regression test.

**Trade-off** Requiring complete minutes discards some genuine calls around outages. It avoids reporting partially observed minutes as low demand. Missingness correlated with traffic can still bias the sample.

**Next** Sol High for the first authorized study. Use Astra Medium for independent statistical review before considering any paired service experiment. Use `git log -1 --oneline -- docs/PROGRESS.md` for the documentation checkpoint.

---

# Forecast calibration and transfer

**Status** Implemented the offline study on main at e3a84de following the protocol at d57abf6. The representative building assessment is pending access to authorized observations and independent monitoring records. There is no change to live model selection, APIs, schema or hosted services.

**Findings** After giving all three models the same history, the weekly model still reduced office 15-minute MAE from 5.172 to 3.775 calls. With an unexpected early peak end it raised MAE from 5.126 to 8.067 and covered only 70.9% of outcomes with nominal 90% intervals. A four-week template can miss an abrupt change. See EXPERIMENTS.md for all conditions, paired uncertainty and private CSV input instructions.

**Validation** Two full calibration runs across four conditions and 20 seeds each produced byte-identical JSON. The CLI read a generated seven-week dataset export and returned the expected count error without source identifiers. Independent review found no causal leakage in the protocol. Regression tests reproduced missing calibration fallback totals, a timestamp overflow and a diagnostic that printed input values. The evaluator now reports each split and the CLI caps inputs and suppresses sensitive values. All ten new tests passed. Full checks with temporary PostgreSQL passed 222 Python, 13 frontend, 16 live browser and one Pages test, including both builds and the local HTTPS/WSS smoke check. No skips or failures. The existing Vite chunk warning remains.

**Study** Follow scripts/calibrate.py through floorcast/calibration_input.py and floorcast/calibration.py to tests/test_calibration.py.

1. How does a recording outage differ from a quiet minute in the model's denominator?
2. Why use separate weeks for selection, interval estimation and testing?
3. Why does a nominal 90% interval fail under an unexpected schedule shift?
4. Why pair by seed instead of treating all blocks as independent replicates?

**Exercise** In a copy of the synthetic study, move the outage to week six and predict the number of calibration targets and fallback blocks at each horizon. Verify the prediction against the report. Keep the frozen experiment unchanged.

**Trade-off** Exact weekly matches capture predictable shifts at a time boundary. They require more history and adapt slowly to surprises. A recent-rate estimate responds sooner but can be noisier.

**Next** Sol High for authorized data validation. Use Astra Medium for independent review of transfer and leakage before making any deployment claim. The documentation commit is discoverable with `git log -1 --oneline -- docs/PROGRESS.md`.

---

# Engineering correction and research validation

| Phase | Implemented and verified | Interview checkpoint |
|---|---|---|
| 1. Audit | Inspected main and ancestor branches, reproduced baseline suites and measurements, and isolated source-confirmed limitations in RESEARCH_AUDIT.md. | How do you distinguish replay reproducibility from model validity? |
| 2. Shared service | Added opt-in shared cabins with partial boarding, intermediate stops, aged-call promotion, maintenance draining and portion-weighted reporting. Verified deterministic transfers and SQLite/PostgreSQL recovery. | Why unload before boarding, and how do you conserve riders and load across a split? |
| 3. Parking | Added separately selectable 1/5/15-minute parking, an uncertainty penalty, and coverage projections. Verified abstention, threshold behavior and forecasting without advancing observation time. | How do prediction uncertainty, dispatch commitment and travel cost change a parking decision? |
| 4. Research | Ran 800 policy trials plus 20 healthy controls. Ran a separate chronological forecast comparison with validation-only model selection. Published the null horizon result and the congestion backlog. | Why pair by seed, and what does fixed-window throughput reveal that drain-only metrics miss? |
| 5. Performance | Moved benchmark computation into a bounded process and kept database writes inside the API worker. Preserved existing 3D controls and defer the Three.js bundle for users who selected elevation. | What latency and memory trade-offs follow from using a child process instead of a thread? |

**Independent review** Astra review reproduced loss of the final door cycle and incorrect sensor mass in a shared cabin. Both now have regression tests. The second review flagged timestamp-driven fallback labels and worker module resolution. Projections now use current readiness explicitly, and worker startup uses the repository root. Also verified legacy event and comparison parity for all 145 archived trials.

**Validation** Lock checks, Ruff, 212 Python tests with disposable PostgreSQL, TypeScript, 13 frontend tests and 16 live browser tests passed. The hosted HTTPS/WebSocket check and static Pages test passed. Public deployment was outside this correction and the repository keeps the release checkpoint on GitHub.

**Performance sample** On this workstation, a nine-trial report caused 10.61 ms p95 scheduling delay in a 5 ms probe with the former thread approach. The subprocess sample measured 0.54 ms p95. Wall time increased from 0.617 s to 0.747 s. Identical runs were returned. For 100 local checkpoint writes the p95 was 1.123 ms for SQLite and 0.944 ms for disposable PostgreSQL over a local socket. These samples do not estimate production network latency. The Three.js bundle still raises Vite's size warning when loaded.

**Limitations** Live service defaults to legacy. Shared parties can split across available space but are still capped at the largest cabin's capacity at submission. Traffic is synthetic, movement uses constant time per floor, and the zero-move horizon result leaves its real-world performance unverified. Selected offline forecast baselines are report outputs. The live controller has no automatic model switching. Live benchmark jobs still share a one-job limit with a 60-second deadline. PostgreSQL calls are synchronous and the hosted backend remains unprovisioned.

**Exercise** Re-run the fixed congestion manifest after changing only the cabin speed. Compare its paired fixed-window throughput and its drain-time mean wait. Explain why a lower observed mean wait can coexist with an uncomfortably large backlog.

**Next** Use Sol High to validate forecast calibration with representative data and assess if the weekly baseline's coverage justifies implementing a live selector. Use Astra Medium for independent statistical review before publishing claims. Check this commit with `git log -1 --oneline -- docs/PROGRESS.md`.

---

# Public release — GitHub Pages

The owner authorized publication of all source on Voltrezzz/FloorCast main and the static Pages replay. Pushed the full Phase 12 history through 3e1814a. [Deployment 8900951945](https://github.com/Voltrezzz/FloorCast/actions/runs/52278334840) succeeded. The separate CI check failed while reconnecting at phone width. The 390 px viewport expanded to 399 px. Reproduced with a delayed WebSocket and fixed the header spacing and logo breakpoints. Added regression coverage at 390, 375, 360 and 320 px without weakening the original assertion. Local rerun passed 202 Python, 13 frontend, 15 live browser and one Pages test, both builds and the HTTPS smoke check. See the latest main checks for final release status.

The release workflow now tests the public URL after deployment with the same Playwright scenario used locally. The test checks the recorded viewer, the 3D canvas, the 2D switch, accelerated playback, exit, reset and absence of backend calls. TypeScript, local playback and the [public replay test at fff8e56](https://github.com/Voltrezzz/FloorCast/actions/runs/52278640724) passed. The Python service and PostgreSQL have not been deployed. No paid services were activated.

---

# Phase 12 — hardening and deployment readiness

**Status** Implementation and local acceptance complete on main at c714375 after 85fb893. External rollout and hosted CI remain pending. The following documentation commit records this checkpoint. GitHub reported Voltrezzz/FloorCast public with Pages enabled. No push, PR, paid resource or deployment.

**Implemented** Role gates for HTTP, origin checks, short-lived signed stream tickets, session-scoped mutation receipts, and a PostgreSQL archive with exclusive worker ownership and expected cursor updates. The browser sends request keys and restores keyboard focus after dismissing a dialog. CI now provisions temporary PostgreSQL and checks the HTTPS workflow and static replay. See docs/CLOUD.md and DATA_SCHEMA.md for operation and recovery.

**Validation** Ran bash scripts/setup.sh and bash scripts/check.sh with a disposable PostgreSQL 16.2 instance. Lock verification, Ruff, 202 Python tests, TypeScript, 13 frontend tests, production build and 14 Chromium tests passed. bash scripts/check-hosted.sh verified login, WSS, playback, pause and reload over loopback TLS. bash scripts/build-pages.sh and npx playwright test -c playwright.pages.config.ts passed the Pages build and one browser test. Zero final failures or skips. A PostgreSQL dump restored into a second test database with equal counts for runs, events, models, reports and mutation receipts. Tests exercised abrupt child process exit, interrupted transactions, missing models, stale cursors, duplicate actions and a second writer.

**Review and limitations** The independent Astra 6.3 Medium source review identified concurrent writers, stale socket credentials, missing model validation and operational gaps. Fixes and tests are in c714375. The reviewer did not execute the tests. Automated axe checks on the dashboard and settings passed. Escape initially lost focus and now returns to the opener. One local reduced-motion Chromium run observed Connected at 482 ms and 1,201,758 encoded JavaScript bytes. These measurements cover a local smoke test, with no production performance guarantee or full WCAG certification. Three.js still triggers Vite's chunk warning. The backend is single-worker and synchronous. Browser sessions scope history. Hosted TLS, limits, costs and backups require verification on the selected provider.

**Study** Follow floorcast/operator_access.py through api.py to storage.py, postgres.py and tests/test_postgres.py. Compare e2e/accessibility.spec.ts with scripts/check-hosted.sh.

1. What does a session cookie establish that a role login does not?
2. Why check a saved cursor even with an exclusive database lock?
3. What should the client do after a crash between reserving a request key and recording its result?
4. Why must a recovered simulation use virtual time instead of host downtime?

**Exercise** Add a test that changes the stream ticket's expiry without resigning it. Verify that the socket is denied and a fresh authenticated view restores access.

**Trade-off** Holding one database session makes ordering and replay easy to reason about. It limits throughput and requires a planned interruption when replacing the worker.

**Next** The approved numbered roadmap ends here. Resolve private source synchronization, then obtain deployment approval before provisioning. Use Sol High for release verification. Astra 6.3 Medium completed the independent review. No further delegation planned.

---

# Phase 11 — analytics and benchmarking

**Status** Complete locally on main at 3ce665b after 4d6105a. The following commit records this checkpoint. Direct main workflow, no PR. The last known GitHub repository was public with Pages enabled at 7512aad. No public push, remote CI or deployment.

**Implemented** floorcast/benchmarks.py runs isolated paired trials, benchmark_metrics.py measures outcomes and computes uncertainty, benchmark_api.py and storage.py persist session reports. web/Benchmarks.tsx and RunDetails.tsx provide interactive comparisons, route matrices, filtering, calls, explanations, fleet utilization, forecast history and exports. Study the API and decision records in DATA_SCHEMA.md and DECISIONS.md.

**Validation** bash scripts/check.sh passed lock verification, Ruff, 196 Python tests, TypeScript, 13 frontend tests, Vite and 13 live browser tests. bash scripts/build-pages.sh and npx playwright test -c playwright.pages.config.ts passed the static build and one Pages test. No failed or skipped tests. The CLI reproduced nine hospital trials. Six separate reports reproduced all 145 trials from their manifests. See EXPERIMENTS.md for results and limitations. The Three.js chunk warning remains.

**Interpretation** The five-seed default studies found no consistent wait advantage from adaptive parking. Service withdrawal changed which hospital passengers were served, so paired wait differences were excluded. The dashboard groups calls by simulated calendar, with a 120-minute web limit and 24-hour CLI limit per study. Longitudinal multiweek aggregation, permanent hosted storage and independent statistical review remain outside these results.

**Study** Trace one seed from generate through trial to summarize and compare. Read tests/test_benchmarks.py and the mobile replay test in e2e/viewer.spec.ts.

1. Why use variation across paired seeds instead of treating every passenger as independent?
2. How can a failure reduce observed wait while worsening service?
3. How does scoring the next minute before updating prevent leakage?
4. Why does the dispatch timer sit outside the replay equality check?

**Exercise** Reuse the residential seeds with a 120-second idle setting. Compare mean changes in waiting and empty floors with the 180-second run, keeping the demand hashes identical.

**Trade-off** Storing inputs, explanations and trace hashes keeps reports smaller than complete event dumps. Recovering every raw event requires the matching engine revision and locks.

**Next** Stop before Phase 12. Use Sol High for hardening and integration, then Astra 6.3 Medium for independent final audit. Start with one engineer. No specialist needed until review.

---

# Phase 10 — advanced building categories

**Status** Complete locally on main in 2021428, following 418488a. Find the handover commit with `git log -1 --oneline -- docs/HANDOVER.md`. GitHub remained public at 7512aad with Pages enabled. Phases 5–10 are local pending a private remote or public publishing authority. No PR, remote CI or deployment.

**Implementation** Load residential, hospital, office, mall, hotel, education and custom presets. Edit signed floors, service groups, restricted access, parking, day-specific traffic, hourly intensity, preferred purposes and staff and medical probabilities. Synthetic clinical parties use dedicated group assignment. Priority and authorization remain distinct. Optional calendar-based priors receive category and floor information independently of traffic generation.

**Validation** bash scripts/check.sh passed lock verification, Ruff, 184 Python tests including 14 new cases, TypeScript, 13 Vitest tests, the production build and 12 Playwright dashboard tests. bash scripts/build-pages.sh and npx playwright test -c playwright.pages.config.ts passed the static build and one Pages replay test. No failed or skipped local checks. Vite retains the Three.js chunk warning. Verified recovery from a Phase 9 archive with delayed sensor packets and a manual call through 920,000 ms. Reproduced parking and sensor comparison JSON byte for byte.

**Results and limitations** All seven seed 42 scenarios drained with zero unserved calls. With the medical elevator offline the hospital recorded all 25 affected calls as unserved. See EXPERIMENTS.md. The presets are illustrative. Traffic windows use whole local hours and repeat weekly. Capacity and role constraints use the existing one-party service model. Purpose preferences depend on matching floor labels. Hospital care and emergency response procedures remain outside this simulation.

**Study** Follow preset creation in floorcast/profiles.py through config.py, demand.py, viewer.py and the eligibility checks in simulation.py. Compare tests/test_profiles.py with web/TrafficEditor.tsx and the statistical assumptions in THEORY.md.

1. Why should changing a car's availability leave the generated traffic identical?
2. What happens when an urgent passenger lacks permission for a restricted destination?
3. How does the generator resume at opening time after a zero-rate window?
4. How could sharing the true schedule with the predictor bias an evaluation?

**Exercise** Move office lunch from noon to 13:00. Reuse seed 42 and compare the fraction of calls ending at the canteen at both times. Verify that editing the generator leaves the initial forecast unchanged.

**Trade-off** Purpose-based multipliers keep scenarios editable as the number of floors grows. They offer less precision than a fully specified matrix of floor-to-floor flows.

**Next** Stop before Phase 11. Recommend Sol High for analytics and benchmarking, with Astra 6.3 Medium for statistical validation where needed. One primary engineer is sufficient initially.

---

# Phase 9 — virtual sensors and floor congestion

**Status** Complete on local main in e1ee4c2, based on Phase 8 checkpoint 155cce3. The following documentation commit is the handover. GitHub remained public at 7512aad with Pages enabled. Phases 5–9 await a private remote or permission to publish publicly. No push, PR, remote CI or deployment.

**Implemented** Enable seeded virtual instruments in Building and demand. Observe separate entry and exit counts, depth, cargo-sensitive load, floor queues, landing, door and heartbeat samples. Inspect estimated riders, utilization and confidence on the dashboard. Delayed observations survive replay and can be filtered by Sensor in the archive. Group dispatch can use queue estimates for simultaneous ordinary calls. When position telemetry is stale or missing, eligible service continues by priority and car ID. The physical safety layer retains authoritative capacity checks.

**Validation** bash scripts/check.sh passed lock, Ruff, 170 Python tests (17 new), TypeScript, 13 Vitest tests, the production build and 11 dashboard Playwright tests. bash scripts/build-pages.sh and npx playwright test -c playwright.pages.config.ts passed the static build and one replay test. No failed or skipped local checks. The Three.js chunk-size warning persists. Restored a Phase 8 SQLite archive at 4000 ms with an onboard withdrawal, completed service and verified recovery again. Confirmed delayed sensor replay across playback steps. Phase 7 parking JSON and the new sensor comparison reproduced byte for byte.

**Results and limits** Over 2400 synthetic transfers, the hybrid estimator had lower aggregate error with both load settings. With no cargo the weight-only baseline won on two of three seeds. See EXPERIMENTS.md. Depth is an anonymous count approximation, heartbeat is sampled on events, and utilization estimates rider slots. Confidence is heuristic. Sensor-enabled forecasts omit party-size estimates. Production sensor calibration and hosted identity and persistence remain pending.

**Learning checkpoint** Trace floorcast/simulation.py through Instruments, SensorSuite and Fusion in floorcast/sensors.py. Read tests/test_sensors.py for noisy and unavailable channels and scripts/compare_sensors.py for paired evaluation. Compare the equations in THEORY.md with the values in web/Sensors.tsx.

1. Why does a late packet need both acquisition time and delivery time?
2. How can cargo bias a weight-only count without an error in the load cell?
3. Why can a missing crossing affect later occupancy estimates even after the counter recovers?
4. Which observations may influence dispatch, and which physical checks belong to the engine?

**Exercise** Repeat the paired experiment with depth disabled. Compare drift and recovery after exits for each seed.

**Trade-off** An absolute empty observation can correct accumulated counting errors quickly. A false empty indication can erase real riders from the estimate, so the filter requires agreement between depth and load.

**Next** Stop at Phase 9. Use Sol High for Phase 10 advanced building categories with one primary engineer. No independent specialist is needed for the initial fixture.

---

# Phase 8 — maintenance and fault management

**Status** Complete on local main. Implementation 8130227 follows the Phase 7 handover at 29c8073. Find the latest checkpoint with `git log -1 --oneline -- docs/HANDOVER.md`.

**Implemented** Schedule inspection windows, withdraw cars, cancel pending orders and restore service from the Maintenance panel. The simulator detects eight classes of diagnostic anomalies from submitted readings. A suspected fault becomes a withdrawal when the operator confirms it. The dashboard shows current availability, active alerts and recent transitions. SQLite v4 retains accepted controls and their effects for replay and export.

**Decisions** Withdrawal takes precedence over same-time calls and parking. It releases unboarded pickups with the original request identity and keeps cars responsible for boarded riders until their authorized destination. Separate dispatch eligibility from the cabin state during controlled closure. Distinguish a lack of available cars from unavailable hall-call observations. Valid calls under maintenance still count toward demand. A feed gap censors overlapping minutes. See ARCHITECTURE.md and THEORY.md.

**Validation** `bash scripts/check.sh` passed lock verification, Ruff, 153 Python tests, TypeScript, 13 Vitest tests, the production build and 10 dashboard Playwright tests. Added 21 Python tests and one browser test. `bash scripts/build-pages.sh` and `npx playwright test -c playwright.pages.config.ts` passed the Pages build and one static replay test. The builds retain the Three.js large chunk warning. A Phase 7 SQLite v3 archive recovered at 900,321 ms, migrated to v4 and replayed through a new order to 1,050,000 ms. The Phase 7 parking report remained byte-identical. A test found the occupancy mismatch comparison was wired to the inactivity rule during development. The corrected rule and regression test pass. No local skips or failures remain.

**Limits** Diagnostic readings are simulated inputs. Confirmed faults use controlled withdrawal with operable doors and motion. Emergency rescue and mechanical failures that physically interrupt travel remain outside the simulator. The fleet settles an empty car at its committed permitted landing, even when other cars can immediately claim its pickup. The local session cookie and origin check scope control access. Hosted operator accounts and durable PostgreSQL storage remain future work. GitHub remained public at 7512aad with Pages enabled. Local main holds Phases 5–8. Remote CI and deployment await authorized publication.

**Learning checkpoint** Start with the tests in tests/test_maintenance.py and tests/test_maintenance_api.py. Follow the availability stage in floorcast/clock.py into simulation.py, anomaly rules in maintenance.py, the observation clock in forecast.py and input ordering in storage.py.

1. Why does the physical cabin state need a separate dispatch eligibility check during withdrawal?
2. How can the old car finish an empty trip while a second car serves the same request exactly once?
3. Why does a valid unserved call count toward demand while an observation gap breaks a minute's evidence?
4. How does recovery preserve the order of maintenance controls and passenger commands accepted at one virtual timestamp?

**Exercise** Extend the withdrawal-and-parking tie test with one car restricted to a different service group. Predict which request stays eligible and which is recorded as unserved. Assert there is only one terminal outcome per request.

**Trade-off** Controlled withdrawal avoids inventing emergency motion and keeps replay deterministic. A car can stay in the withdrawing state for the remainder of its onboard trip, extending actual downtime beyond the planned window.

**Next** Phase 9 covers virtual sensors, fusion and floor congestion. Recommend Astra 6.3 Medium for statistical review, then Sol High for implementation. Keep one primary engineer. A separate reviewer becomes useful if measurement bias, missingness or controller leakage remains unresolved after deterministic tests.

---

# Phase 7 — predictive parking

**Status** Complete locally on main. Implementation 55c8bf5 follows fdfa763. The handover commit is the next commit on main. Run `git log -1 --oneline -- docs/HANDOVER.md` for its ID. No Phase 8 code. GitHub reported a public repository at 7512aad with Pages enabled. Phases 5–7 remain local pending permission to publish publicly or a private remote. No PR, push, remote CI or deployment.

**Implemented** Each idle car can stay, return to the lobby or choose a forecast-driven destination after fixed, adaptive or experimental immediate timing. Default observation is 180 simulated seconds when enabled. A ready forecast, permitted stop and positive score are required for predictive moves. Reservations coordinate the group. A same-time call wins. Assignments invalidate timers and interrupt moving empty cars at the next accessible landing. Dashboard controls, countdowns, targets, explanations, separate parking totals and archive filtering work with both renderers. Existing scenarios default to last landing.

**Key decisions** Advance the predictor inside the simulator on public observations so playback speed cannot change a decision. Compare marginal pickup coverage across the group. Charge for uncertainty, empty travel and reversals. Apply cooldown only to parking. Preserve the SQLite v3 schema by replaying decisions. See DECISIONS.md, ARCHITECTURE.md, DATA_SCHEMA.md and THEORY.md.

**Validation** `bash scripts/check.sh` passed lock verification, Ruff checks and formatting, 132 Python tests (29 new), TypeScript, 13 Vitest tests, the production build and nine Playwright dashboard tests. `bash scripts/build-pages.sh` and `npx playwright test -c playwright.pages.config.ts` passed the static build and one replay test. No skipped or remaining failed local tests. Both builds retain the large Three.js chunk warning. Also verified exact continuation at 230,000 ms from a Phase 6 SQLite archive created at 125,500 ms. The first browser test used the wrong reset label. Regression checks exposed an unsettled initial immediate timer on restore and stale direction after an empty descent. All three were corrected and rerun.

**Measurements** Repeated `.venv/bin/python -m scripts.compare_parking` produced identical JSON for 30 runs. Adaptive versus last landing averaged 7.724 versus 8.208 seconds to board under concentrated demand and 3.550 versus 3.606 seconds with distributed demand. The extra empty travel was 12 and 4 floor intervals over three seeds. Immediate prediction had the shortest average waits but made the most moves. Fixed delay beat adaptive on distributed seed 91. See EXPERIMENTS.md for parameters, uncertainty and tail waits.

**Limits** Two synthetic residential profiles, three seeds, building-wide forecasts and static availability. The heuristic estimates one prospective pickup, treats projected positions as available coverage and uses weighted travel time as a cost proxy. It has no calibrated energy model or guarantee of global optimality. Manual mode cannot train a rate. The lobby baseline is unconditional at expiry when accessible. Same-tick precedence applies to calls queued before the dispatch pass. Already committed motion continues to a permitted landing. Pages provides only the recorded replay. Full operation requires the Python server. Durable hosting and authenticated cross-device session recovery are pending.

**Learning checkpoint** Trace the tie test in tests/test_parking.py through floorcast/clock.py and simulation.py. Work through delay_ms and choose in floorcast/parking.py with THEORY.md. Follow Viewer._collect in floorcast/viewer.py into web/main.tsx and web/ParkingEditor.tsx. Read tests/test_parking_api.py for checkpoint recovery and scripts/compare_parking.py for paired comparisons.

1. Why can sorting only the callbacks present at the start of a timestamp let a parking timer run too early?
2. Why might a car stay still even when one floor accounts for almost all predicted demand?
3. How do reversal penalties and cooldown address different forms of oscillation?
4. Why can a policy produce more parking travel without a matching increase in total empty travel?

**Exercise** In a local test, hold the forecast and car fixed and increase move_cost until a previously chosen move becomes a hold. Predict the threshold from the adjusted saving and margin. Test values on both sides.

**Trade-off** Greedy reservations make simultaneous decisions fast and auditable, but an earlier car can claim a landing that a later car could cover more efficiently.

**Next** Stop at the Phase 7 boundary. After approval, use Sol High for Phase 8 maintenance and fault management. Keep one primary engineer. No specialist is currently required. HANDOVER.md specifies the first test and the missing safe-stop decision.

---

# Phase 6 — adaptive demand learning

**Status** Implementation complete in 6f71b26 on local main, based on 1aaa056. Find the subsequent documentation commit with `git log -1 --format=%H -- docs/HANDOVER.md`. At handover GitHub was public at 7512aad. Phase 5 and 6 remain local pending authorization to publish publicly or a private remote. No PR, remote CI or deployment for these commits.

**Implemented** Choose a pure or configurable residential prior in Building and demand. Observe call rates, boarding-based passenger estimates, next-origin probabilities, uncertainty, drift flags and scoring in the dashboard. Historical origin learning is opt-in, pinned to a dataset version and strictly before the run. SQLite v3 retains model parameters and forecast snapshots, verifies them during recovery and supports owner-scoped JSON export. Reset replays the original inputs. Conventional scheduling remains authoritative.

**Decisions** Use discounted hour-of-week counts, Gamma–Poisson rates with an optional prior, Dirichlet origin estimates, drift detection and conservative readiness checks. Exclude unavailable exposure, use real boarding observations for party size and score each completed minute before updating. See DECISIONS.md, THEORY.md and DATA_SCHEMA.md.

**Validation** Ran bash scripts/check.sh with lock verification, Ruff lint and formatting, TypeScript, production build, 103 pytest, 13 Vitest and 8 Playwright tests passing. bash scripts/build-pages.sh and npx playwright test -c playwright.pages.config.ts passed the separate Pages build and 1 replay test. All 125 local tests passed, none skipped. A test found stale readiness after a coverage gap. Readiness now requires consecutive recent observations. Two browser checks initially matched explanatory text alongside the Complete status and passed with exact status selectors. A database created at 1aaa056 resumed at 125,500 ms, advanced to 230,000 ms and restored identically. Vite still warns about the large lazy 3D chunk.

**Measurements** Repeated `.venv/bin/python -m scripts.compare_forecasts` produced identical JSON. In three paired synthetic replicates the expanding average won on stable test traffic. Pure adaptive learning had the lowest count error, origin log loss and calibration error on shifted traffic. See EXPERIMENTS.md for the split, seeds and results. These scores do not establish any elevator-service improvement.

**Limits** Forecasts remain advisory and building-wide. Imported timestamps provide location evidence without coverage. The rider estimate can be biased by unserved parties. The heuristics and uncertainty estimates need external calibration. Category, destination, rider and service-group specific models, real sensor coverage, parking, cross-building evaluation and durable hosted storage remain pending. No paid LLM calls or training services are required.

**Learning checkpoint** Follow a public pickup from floorcast/viewer.py through forecast.py into learning.py. Read tests/test_learning.py and tests/test_forecast_api.py alongside the equations. Inspect storage.py for the cutoff and recovery checks, web/Forecast.tsx for the dashboard and scripts/compare_forecasts.py for the independent experiment.

1. Why can a CSV of call timestamps tell us about origins without proving how long the building was monitored?
2. How does prior strength change the impact of the first call on floor probabilities?
3. Why are a party's arrival and its observed boarding count separate inputs?
4. What information would leak if a minute were scored after updating from its calls?
5. Why might a stable building favor the expanding average?

**Exercise** Add a third run to the half-life test using a much longer half-life. Predict how the first minute's calls affect the next floor distribution, then verify your answer.

**Trade-off** Decay helps track changes but reduces the sample available to average away noise. The shifted and stable experiments illustrate both outcomes.

**Next** Phase 7 predictive parking requires authorization. Recommend Astra 6.3 Medium and one primary agent. No specialist delegation is needed for the first timer tests. See HANDOVER.md for the first acceptance case.

---

# Phase 5 — multi-elevator scheduling

**Status** Implementation and local validation complete on main in 6f09338, based on 7512aad. The following documentation checkpoint is identified by `git log -1 --format=%H -- docs/HANDOVER.md`. No pull request. Check origin/main and GitHub Actions for publication and CI status. The Pages workflow publishes only a static replay.

**Implemented** The scenario editor configures 1–4 independent elevators. A central dispatcher considers only arrived calls, eligibility, urgency and idle-car summaries. Group assignment preserves feasible simultaneous pickups and minimizes total approach time for those calls. Nearest eligible and directional sweep provide comparators. Active trips keep their owner. Busy but compatible calls wait, urgent calls receive priority and aging prevents indefinite overtaking. Unserviceable requests stay visible in demand history. The dashboard renders separate cabins, capacity, motion, unserved calls and assignment explanations. SQLite saves service options and replays fleet history.

**Decisions and source** See DECISIONS.md and THEORY.md. Trace the subset search in floorcast/dispatch.py, eligibility and callbacks in floorcast/simulation.py, validation in floorcast/config.py and recovery in floorcast/storage.py. Follow floorcast/viewer.py into web/FleetEditor.tsx, RequestForm.tsx, Blueprint.tsx and Model.tsx. The original single-car FCFS fixture remains the default.

**Validation** Ran bash scripts/check.sh with lock verification, Ruff lint and format, TypeScript, Vite build, 78 pytest, 13 Vitest and 7 Playwright tests passing. bash scripts/build-pages.sh and npx playwright test -c playwright.pages.config.ts passed another browser test. No skipped or failing local checks. Vite warns about the lazy 3D chunk exceeding 500 kB. The initial tests failed before fleet configuration existed. A browser test needed accessible-role selectors. Review found a fleet reset issue when returning to FCFS, now covered in e2e/viewer.spec.ts. A database created by the pre-change code at 7512aad resumed at 4,200 ms and completed both trips under the new schema.

**Evidence** tests/test_dispatch.py compares 60 deterministic small matching problems against exhaustive enumeration and replays seeded trips in different time slices. tests/test_storage.py covers two active motion intervals and a denied call across restart. Running `.venv/bin/python -m scripts.compare_dispatch` twice reproduced the results in EXPERIMENTS.md. Each policy completed 347 trips over three seeds. Directional had the shortest average waits but longer worst waits than both other policies.

**Limits** One intact party per trip, static availability, shared door times, two simulated rider roles, four service groups and no in-motion pickups. Simulated access flags do not authenticate human operators. Automatic traffic uses ordinary riders. The 75 kg fallback and 60-second priority promotion are synthetic assumptions. No real-world validation, adaptive prediction, parking, maintenance transitions or hosted backend in this phase.

**Next** Stop until Phase 6 approval. Recommend Astra 6.3 Medium for adaptive demand learning, especially cold-start assumptions, chronological evaluation and leakage review. Use one primary agent. No specialist is needed for the first tests.

## Learning checkpoint

1. Why can a greedy nearest-car choice leave a second request waiting while an eligible car sits idle?
2. Why does a subset of used cars suffice to compare partial assignments?
3. How can urgency change queue order without granting access?
4. Why do all simultaneous releases need to be visible before assignment?
5. What does a shorter average wait conceal about fairness on seed 93?

**Exercise** Modify the simultaneous pickup test so E2 also seats three riders. Predict the assignment from approach time, completed trips and ID order, then run the test.

**Trade-off** Retaining several feasible car subsets avoids a premature greedy choice. Its cost grows exponentially in car count. Four cars need at most 16 subsets. A larger fleet would justify reviewing a different matching algorithm.

---

# Phase 4 — dataset infrastructure

**Status** Implemented directly on main from 1bad696. Verify the latest checkpoint and main CI before beginning Phase 5.

**Implemented** SQLite records scenario revisions, runs, manual inputs and both internal and observed event data. The server reconstructs a run from a saved checkpoint and resumes paused. Data archive browses and exports observed simulation history, validates and previews CSV, JSON, Excel and API data, normalizes times to UTC, records row and batch provenance, handles exact duplicates and conflicts, and archives superseded datasets. See floorcast/storage.py, floorcast/archive_api.py, floorcast/datasets.py and web/Archive.tsx.

**Validation** Ran bash scripts/setup.sh and bash scripts/check.sh. Ruff, TypeScript, Vite build, 52 Python tests, 13 Vitest tests and 6 Playwright tests passed. Unit and integration coverage includes pause and restart, replay and continuation, inconsistent archive rejection, transactional rollback, dataset isolation, stale previews, format round-trips and archived records. Playwright covers phone import, preview errors, dataset browsing, download and archive. The first browser test exposed an unclear direction label, and the format round-trip found a database ID colliding with a source ID alias. Both were corrected.

**Limits** SQLite runs on the local single-worker server. Back up the file or export data before disposing of a workspace. Browser-cookie ownership is scoped to private development. Imported observations are available for inspection. Forecast training, hosted durable storage, role-based access and multi-car dispatch remain later gates.

**Next** After approval, use Astra Medium for Phase 5 scheduling design review and Sol High for implementation.

## Learning checkpoint

1. How does one transaction prevent a checkpoint from referring to unsaved events?
2. Why does replay reconstruct simulation callbacks from inputs?
3. What distinguishes an exact duplicate from an observation conflict?
4. Why preserve source timezone and row number after normalizing time?

**Exercise** Export a two-row dataset as Excel, then preview the export for the same source. Predict the duplicate count. Change a row without changing its source ID and explain the resulting conflict.

**Trade-off** Replay keeps storage portable and inspectable, but recovery takes longer as a run accumulates events. Compare that cost to storing a full engine state at each checkpoint.

---

# Phase 3 — building configuration and passenger generation

**Status** Phase 3 implemented directly on main per owner instruction. Main was fast-forwarded to the green Phase 2 checkpoint 3b83ac8. The Phase 3 commit includes the handover. Find it with `git log -1 --format=%H -- docs/HANDOVER.md`.

**Implemented** An editor for versioned scenario JSON, upper floors and basements, editable purposes and occupancy, floor height, car capacity and door timings. Scenario changes replace the run. The editor and both renderers share the Python configuration. Seeded automatic and hybrid demand uses hourly weekday and weekend profiles. Manual trips accept parties bounded by capacity. See floorcast/config.py, floorcast/demand.py, floorcast/viewer.py and web/ScenarioEditor.tsx.

**Validation** bash scripts/check.sh passed 46 Python tests, 13 Vitest tests, 5 Playwright scenarios, Ruff, TypeScript and the production build. See tests/test_building.py for the original trace and a basement group trip, tests/test_demand.py for replay across different service orders and the conserved synthetic population, tests/test_viewer.py for API revision and mode behavior, and e2e/viewer.spec.ts for the editor, live trip, configuration transfer and maximum-height camera framing.

**Limits** One cabin and 2–20 contiguous floors. Configuration JSON provides an explicit portable copy. Browser sessions and revisions are temporary. The 1,000-request per-run limit bounds the development server. Hourly multipliers and destination weights are synthetic priors. Later phases handle persistent revisions and datasets, multiple cars and calibrated building profiles.

**Next** After approval, use Sol Medium for Phase 4 dataset infrastructure. One primary agent is sufficient initially.

## Learning checkpoint

1. Why should arrival draws be independent of elevator queue length?
2. How does the editor revision prevent overwriting a configuration from another tab?
3. How is a group request counted in mean waiting time?
4. Why does a demand window end independently of the last passenger's trip?

Exercise — export a weekday 08:00 hybrid scenario, import a copy with a Saturday start and compare the deterministic arrival counts with the same seed. Explain the trade-off between easy replay and modelling a service-dependent population.

---

# Phase 2 — procedural 3D visualization

**Status** Complete through the Phase 2 gate. The owner authorized the phase from 1445cb4. Implementation d97edc0 on feat/phase-2-visualization is in [draft PR #3](https://github.com/Voltrezzz/FloorCast/pull/3), based on feat/phase-1-simulator. The checkpoint commit follows the implementation. See HANDOVER.md.

**Implemented** FastAPI ticker, session-specific REST controls, filtered snapshots and WebSocket recovery. React and Vite provide a responsive three-panel dashboard, manual trip requests, virtual time controls, wait statistics, floor counts and event log. The procedural Three.js model provides a moving cabin, selectable floors, horizontal labels, auto orbit, manual pan, zoom, reset, front and isometric views. A reduced-motion setting disables orbit and extrapolation. A 2D elevation runs without WebGL.

**Validation** Ran bash scripts/setup.sh and bash scripts/check.sh. Ruff, TypeScript, Vite build, 52 Python tests, 13 Vitest tests and 6 Playwright tests passed. Ruff checks and formatting, TypeScript checking, 35 Python tests, 13 Vitest tests, Vite build and three Playwright scenarios passed. No skipped or failing tests. [GitHub Actions on d97edc0](https://github.com/Voltrezzz/FloorCast/actions/runs/52138285235) passed. Verified the occupied cabin at five simulated seconds in Chromium at 1380×850 and 390×844. Corrected phone overflow, switching back to 3D after WebGL cleanup and inaccessible floor selectors. Tested loss of the socket and recovery during playback.

**Limits** Sessions reside in a single process. Browser tabs share the session cookie. This is a development viewer for the three-floor fixture. Vite reports a large dynamically loaded model chunk (about 245 KB compressed). WebGL, mobile layout and fallback were tested in Chromium. Real mobile hardware, Codespaces creation and other browsers remain unverified. Further dashboard features depend on later phases for real inputs, including prediction, maintenance, datasets, energy calibration and experiments.

**Next** After approval, use Sol Medium for Phase 3 building configuration and independent passenger generation. One primary agent is sufficient.

## Learning checkpoint

Trace the five-second cabin position through floorcast/viewer.py, floorcast/api.py, web/session.ts and web/Model.tsx. See tests/test_viewer.py and e2e/viewer.spec.ts for recovery behavior.

1. How does the simulator keep moving while the tab is inactive?
2. Why do the snapshot cursor and event sequence have separate meanings?
3. How do the departure and landing times determine position during a downward trip?
4. How does the controller avoid learning a rider's destination from the dashboard?

Exercise — add a test in tests/position.test.ts for the cabin one quarter of the way from L2 to L0. Predict its position before running Vitest.

Trade-off — bounded snapshots repeat data over the network but let the browser recover from a gap in one update. Try measuring the payload before considering a more complex incremental protocol.

---

# Phase 1 — core elevator simulator

**Status** Complete through the authorized headless boundary. Branch feat/phase-1-simulator, implementation d8d44a2, [draft PR #2](https://github.com/Voltrezzz/FloorCast/pull/2) against approved Phase 0. The handover commit follows the implementation.

**Implemented** SimPy 4.1.2, inclusive integer clock, manual residential trips, explicit motion and door transitions, capacity guards, immutable events, separate hall-call projection and FCFS. See floorcast/clock.py, domain.py, simulation.py, tests/test_simulation.py and DECISIONS.md. The check script now formats-checks Python source as well as tests.

**Validation** The first test failed on the missing simulator before implementation. After refreshing uv.lock, bash scripts/setup.sh passed. Ruff flagged import order, corrected before validation. bash scripts/check.sh passed Ruff lint and formatting, TypeScript checking, 32 pytest (21 new) and 11 Vitest cases with zero failures or skips. [GitHub Actions](https://github.com/Voltrezzz/FloorCast/actions/runs/52135987181) passed on d8d44a2. The README example produced 15 events, wait 1 s, ride 7 s and closed idle at 10 s. Seed 71 reproduced 100 completed trips across batch and incremental stepping. These checks measure correctness only.

**Scope** Three floors, one capacity-one car, synthetic travel and door timing, in-memory IDs and events. No mid-trip faults, persistence or UI. Next after approval use Sol High for Phase 2 with one primary agent. Consider independent review only for unresolved synchronization issues.

## Learning checkpoint

Follow the timeout marker in clock.py through the arrival and service callbacks in simulation.py, then compare test_ten_second_trip with test_full_car_defers_and_ties_follow_insertion_order.

1. Why does a numeric SimPy run limit miss final closure at exactly 10 seconds?
2. What information could an externally chosen request ID leak?
3. How do immutable car snapshots preserve historical occupancy?
4. Why does changing playback speed leave simulated wait unchanged?

Exercise — calculate pickup and exit times for a rider going from 2 to 1 with the car starting at 0. Write a test for those times and empty travel.

Trade-off — non-preemptive FCFS makes fairness by arrival easy to verify but can add empty trips and extra door cycles. Compare it with future strategies under identical arrivals.

---

# Phase 0 — architecture and cloud setup

**Status** Approved by owner. Initial main at d086548 contained a README only.

**Implemented** The private GitHub branch docs/phase-0-cloud contains setup and tests (6317dc9), architecture and roadmap (8f1a9e3) and this handover. [Draft PR #1](https://github.com/Voltrezzz/FloorCast/pull/1) tracks the current head. Use git log -1 for the exact checkpoint.

**Decisions** See DECISIONS.md. A shared schema limits what a scheduler can see. Separate clocks and one authoritative engine allow browser-independent replay. The proposed single writer simplifies ordering at the cost of per-run parallelism.

**Validation** Repeated bash scripts/setup.sh and bash scripts/check.sh on Linux with Python 3.12 and Node 24. Locked install, Ruff lint and format, TypeScript and 11 pytest plus 11 Vitest checks passed, zero skipped or failed. Both suites exercise the same cases. [GitHub Actions](https://github.com/Voltrezzz/FloorCast/actions/runs/52135164040) passed on 8f1a9e3. Devcontainer JSON parsed. Codespaces creation, published snapshot restoration, live services and benchmarks remain untested. Branch protection is unverified. No runtime build exists yet.

**Cloud** Codex install and startup instructions saved as a draft. Review and save in environment settings, then publish to reuse. Select the PR branch before merge. No deployment or paid provisioning.

**Next** Review the proposed assumptions and acceptance trace. After approval use Sol High, one primary agent, for Phase 1. Seek Astra review only if a concrete ordering or safety issue remains.

## Learning checkpoint

Trace the allowed fields in contracts/hall-call.schema.json through contracts/cases.json, tests/test_contracts.py and tests/contracts.test.ts. Follow scripts/check.sh into .github/workflows/ci.yml. Compare the first trip in IMPLEMENTATION_PLAN.md with the state transitions in ARCHITECTURE.md.

1. Why can exposing a destination before boarding distort a baseline comparison?
2. Why can a valid JSON event still be impossible in a given building?
3. How does a virtual clock make replay independent of frame rate?
4. What failure can a dependency lock prevent, and what still depends on the host?

Exercise — add a case with a missing or empty request ID, predict both validators' results, then run the check script. Explain why uniqueness still needs a run-level check.

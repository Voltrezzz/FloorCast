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

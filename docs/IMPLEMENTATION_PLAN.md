# Implementation and review gates

The supplied product brief is preserved in FEATURES.md (Parts II–XV) and ROADMAP.md (XVII). Part XVI informs ARCHITECTURE.md. Part XIX informs CLOUD.md. No earlier approved repository plan was present. The owner approved the Phase 0 decisions and fixture before Phase 1.

The smallest useful simulator is a headless, replayable residential trip with a conventional dispatcher. The first visual demonstration adds a browser observing that same run. Each row depends on the preceding verified boundary. Require reproducible setup, relevant automated tests, reviewed limitations and a committed handover at each gate.

| Phase | Work and acceptance |
|---|---|
| 0 | Install from both locks twice, validate shared observations in both languages, document interfaces, failure modes and cloud recovery, submit for review. Require owner approval before 1. |
| 1 | Add SimPy and typed immutable events, clock, one residential fixture, one car, manual requests and FCFS. Test trace below, invalid transitions, capacity, ties, clock controls and headless replay. |
| 2 | Add FastAPI snapshots and ordered WebSocket updates, Vite/React/Three.js renderer and Playwright. Verify geometry from fixture, independent interpolation, camera controls, reduced motion, lightweight fallback, resync and production build. |
| 3 | Validate editable versioned buildings, basement purposes and occupancy. Replay identical seeded automatic traffic across policies and verify manual/hybrid input and clock profiles. |
| 4 | Persist unified events, configs and checkpoints. Round-trip CSV, Excel, JSON and API ingestion with preview, provenance, deduplication, invalid rows and restart tests. |
| 5 | Compare group dispatch against nearest eligible and directional policies. Test heterogeneous cars, simultaneous assignment, priorities, forbidden access and no eligible car. |
| 6 | Test pure and prior cold starts, count updates, uncertainty, drift, model restore, chronological evaluation and fallback against simple baselines. |
| 7 | Test 180-second default simulated timeout, tie cancellation, fixed and adaptive parking, coordination, hysteresis and active service precedence. |
| 8 | Exercise manual maintenance, fault transitions, safe passenger handling, reassignment, return to service and censored learning intervals. |
| 9 | Inject missed counts, direction errors, load noise and outages. Test bounded estimates, confidence, floor queues and degraded scheduling. |
| 10 | Validate residential, hospital, office, mall and custom profiles including restricted groups and specialized priorities. |
| 11 | Reproduce paired experiments, confidence intervals, decision explanations, reports and dashboards from saved manifests. |
| 12 | Verify authenticated writes, browser accessibility and performance, PostgreSQL restore after process loss, full CI and independent audit. Obtain permission before external rollout. |

## First executable scenario for Phase 1

Use an explicitly synthetic fixture with floors 0, 1, 2, capacity one, initial closed idle car at 0, 2 seconds per floor, 1 second each for opening, dwell and closing. Zero transfer time for this fixture. One rider calls at t=0 from 0 to 2. Assign and start opening immediately, board at 1, close from 2 to 3, arrive at 7, exit at 8, finish closing at 10. Expect one boarding, one exit, wait 1 s, ride 7 s, occupancy zero and no pending work. Repeat with pause/resume, reset and changed playback speed. Require identical virtual traces excluding run identifiers.

Add a second waiting rider to verify deferral when full. Reject impossible origins, same-floor trips, invalid quantities and unavailable cars. Verify deterministic same-time order, no double service and a finite stop at the requested horizon. Run without browser, network or database.

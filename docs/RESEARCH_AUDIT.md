# Final engineering audit

Reviewed local main at 50ed05c and the corrections in 530aaf6 and 4a762c5. All locally available branch tips were already ancestors of main. The remote tracking reference was 738ad3f. No remote refresh, push, deployment or paid service activation was performed. The original audit below describes a historical baseline.

## Decision

Use FloorCast for reproducible demonstrations and further synthetic research. Keep collective service as the comparison baseline. Withhold claims about real passenger outcomes, electricity savings, external availability and fleet-wide superiority. Automatic selection remains disabled. The next release decision is whether to publish the validated source and static replay. Publishing main also starts Pages. Check the remote branch against the local history first.

## Confirmed defects and regression tests

| Finding | Reproduction and consequence | Correction |
|---|---|---|
| Elapsed time lost on configuration change | The independent reviewer found that replacing a playing run 35 ms after Play at 360× could save it as replaced at zero. Its last exit and completion belonged in the archive. | 530aaf6 advances once to the request clock before the existing save. tests/test_session_lifecycle.py verifies completion at 10,000 simulated ms and a replacement starting at zero. |
| Unverified withdrawal comparison in compact reports | The report trusted a precomputed effect even when a healthy control was missing, had another seed, policy or traffic digest, or when the stored effect was changed. An extra undeclared policy row also passed. | 4a762c5 checks the trial count and ordered control identities, recomputes paired contrasts and rejects disagreement. Six new tests in tests/test_research_metrics.py failed before the fix. |

The independent reviewer rechecked both corrections. The control check protects against inconsistent inputs to the local summarizer. It does not authenticate externally supplied results.

## Research evidence checked

| Evidence | What was verified | Limits |
|---|---|---|
| Matched office fleet | Reran docs/studies/fleet-office.json. All 45 runs matched saved seed, policy, effective configuration, traffic digest, event digest and metrics. | Five seeds and 30 minutes per run. Fixed, adaptive and horizon intervals for mean wait versus collective include zero. |
| Long service study | Reprocessed five archived full v5 reports through scripts.validate_research.compact_study. Checked frozen manifests, 800 policy runs, 20 healthy controls, passenger and travel accounting, contrasts and all 45 collective table entries at displayed precision. | No fresh six-hour simulations. All 100 horizon runs made zero parking moves and matched collective wait and empty and occupied travel. |
| Forecast study | Recomputed all six summaries with scripts.calibrate.summarize from 120 archived synthetic trials. Matched the presentation’s 15-minute errors and weekly coverage against the log. | These are six conditions using paired seeds. The weekly model’s nominal 90% interval covered 93.1% with repetition and 70.9% under the shift. No independent building sample. |

See EXPERIMENTS.md corrections 5, 6 and 9 for the public reproduction commands. Archived inputs used for the checks were in the local scratch workspace. New engineers can regenerate the reports from the frozen manifests and protocols. Retain the full reports if per-call review is needed.

## Engineering assessment

- Shared-car service, partial boarding and route coordination coexist with legacy replay. A synthetic demonstration cannot validate a physical elevator controller.
- The HTML presentation reads recorded frames. The static Pages build has no live archive. The Python application provides editing, new calls and experiments. Rebuilding a local artifact does not update the public site.
- Experiments use a bounded subprocess. The single synchronous PostgreSQL connection can still delay concurrent viewers. Profile the approved host before setting capacity. Restrict use to the current role and browser-session model until individual account revocation and building permissions are in place.
- CI and Pages have separate workflows. A local test run does not establish a green hosted CI run. The Pages workflow checks its own build and replay independently of the backend suite. Consider a shared release gate before frequent publishing.
- The remaining external checks are real TLS and routing, provider sleep and quotas, retention, backup recovery into an independent cluster, and field authorization with independent monitoring logs. See CLOUD.md and FIELD_STUDY.md.

## Local release checks

- The full run passed dependency locking, Ruff, formatting, 336 Python tests with PostgreSQL, TypeScript, 15 frontend tests and the production build. Vite still warns about a large chunk.
- Live browser tests initially passed 18 of 19. The transfer test timed out while opening the editor on the phone. This had occurred in Phase 11. Commit 61ea991 switches the desktop to 2D so only the phone uses 3D during the transfer. Type checking and three isolated repetitions passed with the same timeout and archive assertions. Simultaneous 3D performance on two physical devices remains unmeasured.
- The disposable staging rehearsal exercised HTTPS, WebSockets, TLS to PostgreSQL, browser isolation, logical backup, restore into a second database on the same cluster, resumed playback and archive recovery.
- The synthetic evidence ZIP passed archive integrity checks. The verification script passed after extraction against the corrected repository.
- Local HTTPS, WSS and PostgreSQL controls, the static Pages replay test and the 12-slide offline presentation build passed. The full browser suite was not repeated after the phone test change.

# Engineering correction baseline

Baseline main is 9ac6fce. All branch tips present at the audit are ancestors of main. Existing Phase 11 reports are the frozen reference. See EXPERIMENTS.md for their manifests and results.

## Confirmed limitations

| Finding | Evidence | Consequence |
|---|---|---|
| Each car serves one party at a time | Simulation assigns one active request and dispatch ranks idle cars | Multiple seats cannot carry independent trips during the same sweep |
| Directional dispatch chooses the next idle-car assignment | dispatch.py receives idle-car positions with no onboard routing state | Directional experiments cannot support claims about collective or SCAN service |
| Predictive coverage uses the next-minute forecast | parking.choose weights a one-minute origin distribution and eligible idle cars | Mixed-horizon and busy-car effects are unmeasured |
| Published studies use short synthetic workloads | Phase 11 ran five seeds per 30-minute scenario | Results are exploratory |
| Benchmark execution uses a background thread and storage uses synchronous SQL | benchmark_api.py and postgres.py | Latency interference is plausible and requires measurement |

The read-only audit passed 199 default Python tests, three PostgreSQL tests run separately, 13 frontend tests, 15 live browser tests and one Pages test. Builds and local HTTPS/WSS passed. All 145 saved trials reproduced canonical simulation output, excluding dependency lock hashes. Dispatch, forecast, parking and sensor comparison scripts also reproduced byte-for-byte over two invocations.

## Corrections under test

Preserve the legacy engine and introduce explicit shared-car selection. Add intermediate pickups, partial boarding and per-passenger measurements. Compare dispatch and parking independently. Freeze the evaluation before examining held-out results. Profile before choosing storage and rendering optimizations.

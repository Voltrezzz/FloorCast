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

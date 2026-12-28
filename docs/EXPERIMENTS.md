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

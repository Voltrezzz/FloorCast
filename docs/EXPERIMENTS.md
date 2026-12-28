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

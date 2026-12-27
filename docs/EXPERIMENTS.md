# Evaluation protocol

No runs or measured improvements yet. The contract fixtures test formats only.

1. Save a manifest with Git revision, lock versions, building and demand versions, independent demand/sensor/policy seeds, virtual horizon, warm-up, model cutoff, policy parameters and metric definitions.
2. Split chronologically into training, validation and final test. Hold out independent traffic scenarios including shifts, congestion, maintenance and sensor loss. Fit transformations on training data. Use only observations available by each decision time. Freeze tuning before the test. Log any online updates after prediction.
3. Replay identical exogenous arrivals across FCFS, nearest eligible, collective, SCAN/LOOK variants, fixed lobby, last-floor and adaptive policies. Separate parking and dispatch effects. Simulated measurements may differ by policy. Never train on predicted labels.
4. Report paired differences across independent seeds with uncertainty intervals over runs. Record mean and p95 wait, ride and total, unfinished queue and censoring, throughput per simulated hour, worst group wait, empty travel, stops, availability and violations. Label uncalibrated energy as a proxy. Score count forecasts with MAE and floor probabilities with log loss. Report failures and baseline wins.
5. Archive raw references, parameters and results together. Re-run a manifest and compare canonical event streams and metrics before reporting.

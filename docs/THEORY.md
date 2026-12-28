# Working assumptions for review

Discrete events advance time directly to the next change. A 60× viewer changes playback pacing only. For an initial uniform shaft, travel time is absolute floor difference times configured time per floor. Opening, dwell and closing consume distinct durations. This omits acceleration and irregular heights and must be revisited for heterogeneous buildings.

For arrival a, boarding b and exit e require a ≤ b ≤ e. Wait = b − a, ride = e − b, total = e − a. Track unfinished demand separately to avoid rewarding policies that leave people behind. FCFS orders calls by arrival and stable sequence. It gives a reproducible comparator but can waste travel.

For each observed time bucket estimate request rate as calls divided by observable exposure. Passenger rate requires separate counts. With floor counts nᵢ and positive Dirichlet priors αᵢ, the posterior predictive probability is (nᵢ + αᵢ) / Σⱼ(nⱼ + αⱼ). Keep priors separate from evidence. Zero exposure gives no rate estimate. With no evidence or prior use conventional service. Check dispersion before assuming independent Poisson increments. Validate smoothing and recency on past data only.

Estimate cabin count from prior count + entries − exits. Compare with net measured passenger load divided by calibrated average passenger mass. The latter is noisy and biased by luggage. Track uncertainty, correlations and missing channels before combining. Clamp estimates to physical limits and retain discrepancy flags. Safety checks use the engine's capacity guard.

Dispatch filters hard constraints first. Rank feasible actions by Σ wₖ cₖ / sₖ for nonnegative weights summing to one, positive reference scales fixed on training scenarios and costs for wait, ride, energy proxy, empty distance, congestion, unfairness and relocation. Record terms and tie breaks. Avoid claiming global optimality. Park only after uninterrupted idle time when expected savings exceed movement costs plus a hysteresis margin. Calibrate margins, cooldown and adaptive bounds on validation runs.

## Synthetic demand in Phase 3

The generator uses piecewise-constant hourly rates. For a configured rate r in trips per person per hour and population N, the per-millisecond intensity is r × N × profile / 3,600,000. Weekday morning and evening peaks use factor 1.5, overnight hours 0.18, other weekdays 0.7 and other weekend hours 0.9. Sample an exponential gap within each rate window. Resample at the next hour when the draw crosses the boundary. Quantize gaps to milliseconds.

Choose an origin by the simulated population. Weekday morning peaks increase upper-floor origin weights. Evening peaks favor the lobby and the lowest basement designated Parking. Destinations use estimated occupant weights, a floor minimum of one and a morning bias toward exits. Sample a group uniformly up to the configured maximum and the origin's available population. Update the population ledger when a group intends to move. This bounds the origin population independently of trip completion. These assumptions are synthetic priors for replay, with empirical calibration deferred.

## Phase 5 dispatch rules

Priority is separate from role. After 60 simulated seconds in the queue, an ordinary call joins urgent traffic in original arrival order. This synthetic threshold bounds overtaking by new calls once a compatible car becomes free. A long active trip can still push the actual wait beyond 60 seconds.

- **Group** considers calls by priority then observed sequence. Keep a call if it can be assigned along with all previously accepted calls in this round. A dynamic program retains the best partial assignment for each subset of occupied cars. A later choice depends only on the free cars, so higher-cost permutations of the same subset can be discarded. The score orders plans by summed empty approach milliseconds, summed prior trip counts on the selected cars, then the sequence of car IDs. Door opening time is shared, so it adds the same cost to every plan with the same accepted calls. For C cars and Q queued calls, matching takes at most Q × C × 2^C candidate extensions after sorting. The configured limit of four cars keeps this small. This optimizes the current batch only.
- **Nearest eligible** takes calls in the same priority order, greedily selecting the closest remaining compatible idle car by floor distance, then car ID. It ignores differences in speed.
- **Directional** visits cars in ID order. Within a priority tier it sweeps in the last travel direction, initially up. Take the nearest aligned pickup ahead or turn at the furthest opposing call ahead. When none remain ahead, apply the reverse sweep. Break ties by sequence. The oldest aged call overrides the sweep. This LOOK-inspired adaptation chooses pickups at trip boundaries without inserting intermediate stops.

Example — E1 at L0 seats three, E2 at L2 seats one. A solo caller followed by a party of three both request L0 at the same instant. Nearest assigns E1 to the solo caller. Group retains both feasible first choices, then assigns E2 to the solo caller and E1 to the larger party. Compare the test in tests/test_dispatch.py with the measured counterexamples in EXPERIMENTS.md.

## Phase 6 forecast mathematics

Each completed minute contributes one exposure unit and a vector of observed origin counts. Discount previous data by `2^(-1 / half_life_minutes)` per monitored minute. Store totals by local weekday and hour. At prediction time, weight the matching weekday and hour by 1, the same hour on a similar day (weekday or weekend) by 0.75, the same hour across day types by 0.25 and all other hours by 0.1. This pools sparse contexts without adding the same observation twice. These weights are synthetic defaults. Imported origin counts receive the same context weights and decay once monitoring begins. Without coverage metadata, they add no rate counts or exposure.

**Origins.** Let nᵢ be weighted evidence for floor i. For a pure start return no distribution until an origin is available, then use symmetric Jeffreys smoothing (0.5 per floor). A residential prior distributes the configured strength across floors proportional to the square root of one plus estimated occupants, adding one for a lobby, reception or parking floor. Increase the entrance addition to eight on weekdays from 16:00 up to 20:00 to model returns home. This differs from the synthetic arrival generator. The assumptions are configurable in strength and have no observed event IDs.

For total concentration T = Σ(nᵢ + αᵢ), the Dirichlet posterior gives next-call probability pᵢ = (nᵢ + αᵢ)/T and standard deviation of that probability √(pᵢ(1 − pᵢ)/(T + 1)). With weighted counts the posterior is an approximation. A precise probability estimate can still describe a highly unpredictable next pickup.

**Rates.** Let C and E be weighted call count and covered minutes. Pure mode uses C/E for E > 0. With a prior of strength s and expected hourly rate r, add s to C and 60s/r to E. This is a Gamma–Poisson update in shape and rate form. For positive adjusted C and E the next-minute count has mean λ = C/E and model-based standard deviation √(λ(1 + 1/E)). Pure mode with observed silence returns rate zero and unknown count uncertainty because the shape would be zero. Zero exposure without a prior gives no estimate. Clustering and variable arrival intensity can make these uncertainty estimates optimistic.

**Drift and fallback.** Compare adjacent five-minute windows with equal exposure. Flag a count change when |A − B| > 3√(A + B), a Poisson noise heuristic. Also flag an origin change when each window has at least ten calls and half the sum of absolute differences in their normalized origin frequencies reaches 0.5. Rebuild the working estimates from the newer window, retain lifetime audit counts and hold fallback for five more monitored minutes. A ready estimate requires at least ten weighted covered calls, five consecutive monitored minutes, current coverage and a positive rate. These thresholds are heuristics. Repeated testing and naturally changing traffic can cause false alarms.

**Scoring.** Compare each minute's count with its previous prediction using absolute error. Score actual pickup floors with negative natural log probability. To evaluate probability calibration, group top-floor confidence into ten equal-width bins. Sum the absolute difference between correct picks and summed confidence within each bin, then divide by scored calls. Ties select the first floor in ascending order. The live display excludes unavailable predictions and reports denominators. The paired experiment uses explicit cold fallback values for equal coverage.

## Phase 7 predictive parking

**Timing.** Fixed-delay prediction uses D = 180,000 virtual ms by default. Adaptive timing uses D while evidence is insufficient. For a ready time-conditioned rate λ calls/min, estimate the interval as 60,000/λ ms. If at least two calls have arrived, average that estimate with the mean of the latest ten or fewer observed gaps to get I. Use F free cars, A available cars, Q waiting calls, peak accessible origin probability standard deviation σ, travel time T to that origin and cost multiplier k.

```text
delay = D × sqrt(I × F / D) × (1 + (A − F + Q) / A + 2σ) + k × T
```

Round to milliseconds and clamp to the adaptive bounds. The square root dampens sensitivity to very short or long intervals. More idle cars share demand. Scarce capacity, queued calls, uncertainty or a costly move temper the response. Twice the probability SD is a heuristic uncertainty scale. The hour and day enter through λ and the origin estimates. The earliest allowed check also respects cooldown, which can extend beyond the adaptive bounds. A hold during monitored demand permits another check at the next minute boundary.

**Position.** At a decision, compare pickup travel from the group before and after moving one car to a permitted unreserved landing x. Use the fastest eligible approach to each permitted origin i from idle cars and the projected endpoints of cars already parking. Let Δᵢ be the reduction in that approach time in milliseconds. A negative Δᵢ penalizes abandoning coverage. Probability pᵢ and its standard deviation sᵢ come from the forecast. Keep the original probability mass when excluding inaccessible origins.

```text
q = 1 − exp(−λ)
adjusted saving = q × (Σ pᵢ Δᵢ − Σ sᵢ |Δᵢ|)
score(x) = adjusted saving − k × travel_ms(x) − minimum margin − reversal margin
```

The plug-in Poisson approximation q estimates the chance of at least one call in the next minute. The score credits one prospective pickup. The uncertainty deduction is conservative about changes in either direction. It is a heuristic, with correlated floor probabilities and no guarantee of a joint confidence bound. Apply the reversal margin only for returning to the origin of the previous parking move. Choose the highest strictly positive score, breaking ties by ascending floor. Otherwise hold. Each landing starts a cooldown that delays the next parking decision without delaying service. A first move can improve the next pickup yet increase total empty travel or delay a call made while the car is in motion.

For example, the first adaptive move in concentrated seed 17 starts at 819,122 ms. The car considers L0 to L4 with a 2.25 calls/min forecast and 87.1% peak probability (SD 6.1 percentage points). The adjusted saving is 5,768 ms after a 523 ms uncertainty allowance. Eight seconds of empty travel at k = 0.25 costs 2,000 ms. Subtracting a further 500 ms leaves about 3,268 ms of modeled benefit. Compare with the measured complete-run waits in EXPERIMENTS.md. These weights need calibration and do not measure electrical energy.

## Phase 8 observation gaps

Calendar minutes are half-open intervals [t, t + 60,000 ms). A complete monitored minute gives an observed count, which can be zero. Any positive overlap with hall feed downtime censors the minute. Exclude its entire count from training and score denominators. Calls accepted during the gap still belong to the run trace. The internal forecast clock advances by covered minutes plus censored minutes, while statistical exposure counts only covered minutes. The missing update clears the consecutive evidence window and preserves earlier estimated rates. During a partial gap, the fallback flag protects adaptive parking even before the minute closes. Boarding measurements follow a separate observation stream.

Diagnostic thresholds are synthetic assumptions. Alert when the heartbeat age exceeds 5 seconds, travel exceeds its commanded deadline by 2 seconds, doors exceed the deadline by 1 second or an outstanding command sees no progress for 10 seconds. Detect a floor outside the building, a disconnected sensor link, a noninteger or out-of-capacity count, a mismatch with an independent count, or load outside 0 through rated kilograms. A normal reading for the same signal clears its suspicion. These rules apply to submitted observations and do not infer actuator behavior.

## Phase 9 sensor fusion

Each transfer generates separate entering and exiting detections. A missed crossing disappears. A surviving crossing can reverse direction. Each direction can independently gain one false detection. The time-of-flight model abstracts a depth scan as a noisy absolute count, and the floor sensor scans the current waiting population. Both use independent missed and false detections. A disconnected channel returns a missing reading. Load simulation sums triangular rider masses (40 kg minimum, 75 kg mode, 110 kg maximum) and configured cargo once per party. An explicit party mass already includes equipment. The physical total is checked against rated mass. A measured load adds zero-mean Gaussian noise and clips at zero.

The isolated counter baseline integrates entries minus exits and clips to capacity. The hybrid filter applies the increment to its own previous estimate. The resulting candidate gets weight (1 − miss) × (1 − reversal) × (1 − false detection) × previous reliability. An impossible increment reduces that weight by a factor of four. Depth gets (1 − miss) × (1 − false detection). Weight-based riders equal measured kilograms divided by the assumed average mass. The weight-channel coefficient is 0.6 / (1 + (load noise SD / average mass)²), discounting load because of passenger variation and cargo. Clamp each candidate to [0, capacity]. Round their weighted mean to obtain the estimated count.

For total weight W and weighted mean absolute disagreement D in riders, confidence is min(1, W/2)/(1+D). The next increment reliability uses min(1,W)/(1+D). Missing all usable evidence yields unknown occupancy and zero reliability until an absolute channel recovers. A zero depth count and load below a quarter of assumed rider mass reset hybrid drift when noise SD is below the same threshold and miss probability is below 0.25. This sets confidence to 0.95. These are heuristic quality scores requiring calibration. Floor queue quality uses the depth coefficient with a 0.5 minimum for dispatch. The space percentage is estimated riders divided by passenger capacity. It approximates occupied rider slots. Actual cargo volume is unknown.

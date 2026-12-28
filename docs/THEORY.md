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

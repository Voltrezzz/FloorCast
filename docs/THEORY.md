# Working assumptions for review

Discrete events advance time directly to the next change. A 60× viewer changes playback pacing only. For an initial uniform shaft, travel time is absolute floor difference times configured time per floor. Opening, dwell and closing consume distinct durations. This omits acceleration and irregular heights and must be revisited for heterogeneous buildings.

For arrival a, boarding b and exit e require a ≤ b ≤ e. Wait = b − a, ride = e − b, total = e − a. Track unfinished demand separately to avoid rewarding policies that leave people behind. FCFS orders calls by arrival and stable sequence. It gives a reproducible comparator but can waste travel.

For each observed time bucket estimate request rate as calls divided by observable exposure. Passenger rate requires separate counts. With floor counts nᵢ and positive Dirichlet priors αᵢ, the posterior predictive probability is (nᵢ + αᵢ) / Σⱼ(nⱼ + αⱼ). Keep priors separate from evidence. Zero exposure gives no rate estimate. With no evidence or prior use conventional service. Check dispersion before assuming independent Poisson increments. Validate smoothing and recency on past data only.

Estimate cabin count from prior count + entries − exits. Compare with net measured passenger load divided by calibrated average passenger mass. The latter is noisy and biased by luggage. Track uncertainty, correlations and missing channels before combining. Clamp estimates to physical limits and retain discrepancy flags. Safety checks use the engine's capacity guard.

Dispatch filters hard constraints first. Rank feasible actions by Σ wₖ cₖ / sₖ for nonnegative weights summing to one, positive reference scales fixed on training scenarios and costs for wait, ride, energy proxy, empty distance, congestion, unfairness and relocation. Record terms and tie breaks. Avoid claiming global optimality. Park only after uninterrupted idle time when expected savings exceed movement costs plus a hysteresis margin. Calibrate margins, cooldown and adaptive bounds on validation runs.

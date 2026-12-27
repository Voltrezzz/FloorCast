# PART II — PRODUCT VISION

## 5. Core objective

FloorCast is an intelligent elevator traffic simulation platform that learns building-specific passenger demand and optimizes elevator dispatching and idle parking.

Conventional elevators may remain at their last visited floor or follow fixed parking policies.

FloorCast must evaluate whether positioning idle elevators at strategically selected floors can reduce future passenger waiting time without introducing excessive energy consumption or unnecessary movement.

The platform must also optimize active elevator assignments, passenger congestion, restricted access, service priorities and maintenance-related availability.

FloorCast must remain a simulation and research platform.

Do not claim that it is certified or suitable for directly controlling real elevator hardware.

---

# PART III — BUILDING CONFIGURATION

## 6. Building-agnostic architecture

Do not hardcode one building layout.

Support configurable presets for:

- Residential apartments.
- Hospitals.
- Corporate offices.
- Shopping malls.
- Hotels.
- Educational institutions.
- Custom buildings.

Allow configuration of:

- Building name and category.
- Upper floor count.
- Ground floor.
- Underground basement levels.
- Parking floors.
- Floor heights.
- Elevator count.
- Elevator shaft positions.
- Floor purposes.
- Estimated occupancy.
- Building operating schedules.
- Passenger categories.
- Elevator capacities.
- Rated load.
- Movement speed.
- Acceleration and deceleration.
- Door opening and closing durations.
- Accessible floors.
- Restricted floors.
- Elevator service groups.
- Maintenance schedules.

Use stable floor identifiers and support negative floor indices for underground levels.

All configuration must be validated.

## 7. Floor purpose presets

Provide editable floor presets including:

- Reception.
- Parking.
- Residential.
- Workspace.
- Canteen.
- Cafeteria.
- Conference hall.
- Hospital ward.
- Diagnostics.
- Operating theatre.
- Emergency department.
- Staff-only floor.
- Retail.
- Cinema.
- Gym.
- Hotel rooms.
- Custom.

Each preset must define initial assumptions about occupancy, operating hours, passenger categories, arrival rates and origin-destination probabilities.

Treat these assumptions as statistical priors, not actual observations.

Allow users to customize them without manually entering thousands of passenger records.

Support configuration import, export, duplication and versioning.

---

# PART IV — PROCEDURAL 3D VISUALIZATION

## 8. Visual identity

Create a professional architectural engineering dashboard.

Use a dark navy or charcoal background, technical grid lines, restrained cyan and white outlines, transparent structural elements and subtle status colours.

Avoid generic purple gradients, excessive rounded cards, unnecessary glow effects and decorative AI imagery.

The interface should resemble an interactive engineering digital twin rather than a game or generic admin dashboard.

## 9. Procedural building generation

Use Three.js with React Three Fiber, or another justified lightweight browser-based 3D solution.

Generate building geometry directly from the building configuration.

Do not require manually created Blender models or separate 3D assets for every building.

Render:

- Building floor slabs.
- Transparent or cutaway walls.
- Elevator shafts.
- Individual elevator cabins.
- Basement parking levels.
- Floor labels.
- Floor-purpose annotations.
- Restricted floor indicators.
- Elevator service categories.
- Maintenance indicators.
- Passenger congestion indicators.

Support different building heights, floor counts and elevator arrangements.

## 10. Orbiting camera and animation

Implement a slow, continuous camera orbit around the building.

The camera must provide a clear view of the elevator shafts and all floors.

Elevators must move independently upward and downward while the camera rotates.

Support:

- Automatic rotation.
- Pause and resume rotation.
- Manual orbit controls.
- Zoom.
- Pan.
- Reset camera.
- Adjustable rotation speed.
- Orthographic or perspective viewing.
- Front elevation view.
- Isometric view.
- Reduced-motion mode.

Keep rotation smooth and restrained.

Do not rotate floor labels into unreadable orientations.

Use camera-facing labels or a separate screen-space annotation layer.

Allow selection of individual elevators and floors.

Elevator movement must correspond to actual simulation state.

Interpolate visual movement between simulation updates.

Do not use rendered animation as the source of simulation truth.

The simulation must continue correctly even when rendering is paused, the browser tab is inactive or the 3D view is disabled.

Provide a lightweight 2D fallback for low-performance devices.

## 11. Dashboard layout

Create a three-panel engineering dashboard.

Left panel — system telemetry:

- Average passenger waiting time.
- Median and P95 waiting time.
- Passengers served.
- Unserved requests.
- Active passenger requests.
- Elevator utilization.
- Estimated energy consumption.
- Empty travel distance.
- Dataset size.
- Model learning status.
- Prediction confidence.
- Available elevator capacity.

Centre panel — interactive 3D building:

- Procedural blueprint.
- Orbiting camera.
- Animated elevators.
- Current elevator positions.
- Occupancy indicators.
- Assigned destinations.
- Predicted parking destinations.
- Maintenance status.
- Congestion visualization.

Right panel — floor hierarchy:

- Floor number.
- Floor purpose.
- Current waiting passengers.
- Predicted passenger demand.
- Arrival and departure frequency.
- Accessible elevator groups.
- Floor-specific traffic status.

Bottom control panel:

- Virtual clock.
- Simulation date.
- Simulation speed.
- Play and pause.
- Reset.
- Manual request creation.
- Special event injection.
- Current scheduling policy.

Provide additional pages for analytics, datasets, experiments, building configuration, elevator profiles and maintenance management.

---

# PART V — SIMULATION ENGINE

## 12. Discrete-event simulation

Implement a deterministic discrete-event simulation engine.

Prefer SimPy or a justified custom event scheduler.

Support events including:

- Passenger arrival.
- Hall call.
- Elevator assignment.
- Elevator movement.
- Elevator arrival.
- Door opening.
- Passenger boarding.
- Passenger exiting.
- Door closing.
- Idle timeout.
- Predictive repositioning.
- Maintenance activation.
- Maintenance completion.
- Sensor failure.
- Fault detection.
- Demand-model update.

Use a priority queue or appropriate event scheduling structure.

Support reproducible random seeds.

## 13. Virtual simulation clock

Do not depend on the actual wall clock for passenger demand generation.

Implement an independent virtual clock.

Allow users to configure:

- Starting date.
- Starting time.
- Simulation duration.
- Weekday or weekend.
- Simulation speed.
- Pause and resume.
- Reset.
- Fast-forward.
- Headless batch execution.

Support visual simulation speeds such as 1x, 10x, 60x and 360x.

Support headless simulation of days, weeks or months without rendering every event.

All timestamps, idle timers, maintenance schedules and traffic profiles must use simulation time.

## 14. Simulation modes

### Automatic mode

Generate passenger demand independently using configured building profiles and statistical distributions.

### Manual mode

Allow users to create passenger requests by selecting origin floor, destination floor, passenger count, passenger category and request priority.

### Hybrid mode

Combine automatic passenger generation with manually injected events.

### Experiment mode

Run reproducible simulations under different scheduling strategies and compare performance.

### Stress-test mode

Simulate congestion spikes, elevator failures, sensor errors, maintenance periods and unexpected changes in passenger behaviour.

---

# PART VI — PASSENGER DEMAND GENERATION

## 15. Synthetic traffic modelling

Develop an independent passenger demand generator.

Use appropriate statistical techniques including:

- Time-dependent Poisson arrival processes.
- Conditional probability.
- Origin-destination matrices.
- Weighted categorical distributions.
- Group arrival modelling.
- Floor occupancy constraints.
- Weekday and weekend profiles.
- Time-of-day patterns.
- Random demand fluctuations.
- Special event schedules.

Support:

- Up-peak traffic.
- Down-peak traffic.
- Interfloor traffic.
- Two-way traffic.
- Low-demand periods.
- Sudden congestion.
- Shift changes.
- Lunch breaks.
- Residential departure and arrival patterns.
- Hospital visiting hours.
- Mall weekend traffic.

Allow passengers to arrive in groups rather than assuming one request represents one person.

Maintain consistent population and occupancy constraints where applicable.

The generator must be independent of the ML predictor.

Never allow the forecasting model to generate its own training labels.

The simulator represents the external environment. The ML engine observes that environment.

Use independently configured or held-out traffic patterns to test whether learning generalizes beyond the initial presets.

---

# PART VII — DATA ARCHITECTURE

## 16. Unified event storage

Maintain a centralized, structured event database.

Do not create physically separate databases for every elevator.

Use logical profiles and filtering based on:

- Building ID.
- Elevator ID.
- Elevator group.
- Passenger category.
- Floor.
- Time period.
- Operational status.
- Request priority.
- Event source.

Separate passenger demand events from elevator service events and sensor observations.

Maintain stable identifiers linking related events.

Record:

- Request ID.
- Building ID.
- Virtual timestamp.
- Origin floor.
- Destination floor, when known.
- Requested direction.
- Passenger count, when observed or estimated.
- Passenger category, when legitimately available.
- Request urgency.
- Assigned elevator.
- Elevator service group.
- Boarding timestamp.
- Exit timestamp.
- Waiting duration.
- Journey duration.
- Elevator occupancy.
- Measured load.
- Sensor confidence.
- Elevator availability.
- Maintenance status.
- Event provenance.

Do not assume that a conventional hall call reveals passenger destination, identity or exact passenger count.

Distinguish simulator ground truth from information actually available to the scheduling controller.

## 17. Dataset management

Support:

- Automatic event collection.
- CSV import.
- Excel import.
- JSON import.
- Generic event ingestion API.
- Automatic column mapping.
- Schema validation.
- Duplicate detection.
- Missing-value handling.
- Timestamp normalization.
- Import preview.
- Dataset export.
- Dataset filtering.
- Dataset reset.
- Dataset versioning.

Separate:

1. User-editable configuration.
2. Synthetic traffic assumptions.
3. Observed historical events.
4. Derived statistical features.
5. Trained model parameters.

Historical observations should not be silently overwritten.

Allow corrections through explicit, logged operations.

Clearly label synthetic, manual, imported and future live data sources.

## 18. Event source abstraction

Implement interchangeable event sources:

- SyntheticEventSource.
- ManualEventSource.
- CSVEventSource.
- APIEventSource.
- FutureLiveElevatorEventSource.

The simulation and learning architecture should consume standardized events regardless of their source.

Future real-world integration must not require rewriting the core demand model.

---

# PART VIII — ADAPTIVE MACHINE LEARNING

## 19. Cold-start handling

Support buildings with zero historical data.

Initialize demand predictions using building category, floor purposes, estimated occupancy and configurable statistical priors.

Also support a pure cold-start mode using conventional scheduling without informative priors.

Compare both approaches experimentally.

## 20. Building-specific learning

Implement adaptive demand estimation that progressively learns from observed passenger events.

Begin with interpretable statistical models rather than deep learning.

Use:

- Conditional probability.
- Bayesian updating.
- Dirichlet-multinomial estimation for floor probabilities.
- Poisson or negative-binomial demand models where appropriate.
- Exponential smoothing.
- Sliding-window statistics.
- Time-bucket aggregation.
- Online learning.
- Recency weighting.

Learn demand based on:

- Time of day.
- Day of week.
- Floor purpose.
- Origin floor.
- Destination floor, when available.
- Passenger category.
- Elevator service group.
- Recent congestion.
- Historical request intervals.

Estimate both request arrival rates and passenger arrival rates.

Use hierarchical smoothing to share statistical information between related floors, elevator groups and building categories when local data is sparse.

Do not train unnecessarily complex models on tiny datasets.

## 21. Adaptive behaviour

As observations accumulate, reduce dependence on initial assumptions where the evidence supports it.

Implement:

- Uncertainty estimation.
- Confidence calibration.
- Concept drift detection.
- Recent-data weighting.
- Periodic model evaluation.
- Model versioning.
- Safe fallback to conventional scheduling.

Allow users to inspect how the model changes over time.

Support configuration changes without destroying historical data.

Detect changes such as:

- Cafeteria relocation.
- New floor usage.
- Modified working hours.
- Different hospital shift patterns.
- Increased building occupancy.
- Seasonal traffic changes.

## 22. Advanced ML extensions

Only introduce advanced models after statistical baselines are implemented and evaluated.

Potential extensions:

- Random Forest.
- Gradient boosting.
- Poisson regression.
- Time-series forecasting.
- Transfer learning.
- Multi-task learning.
- Domain adaptation.
- Reinforcement learning.

Do not implement an advanced model merely because it sounds impressive.

Require a measurable advantage, justified data requirements and a clear evaluation strategy.

---

# PART IX — MULTI-ELEVATOR INTELLIGENCE

## 23. Elevator profiles

Support heterogeneous elevator groups including:

- General passenger elevators.
- Staff elevators.
- Medical transport elevators.
- Service elevators.
- Freight elevators.
- Express elevators.
- Custom categories.

Each elevator must have independent:

- Capacity.
- Rated load.
- Speed.
- Accessible floors.
- Authorized passenger categories.
- Service group.
- Availability.
- Maintenance status.
- Occupancy.
- Operational history.

## 24. Access and priority constraints

Distinguish authorization from urgency.

A staff member is not automatically a critical-priority passenger.

Support role-based floor access and service eligibility.

Evaluate request urgency independently.

Filter ineligible elevators before calculating assignment costs.

Never violate access restrictions to improve performance metrics.

Implement fairness and request aging to prevent indefinite starvation of lower-priority requests.

## 25. Centralized group controller

Coordinate all eligible elevators through a central scheduling controller.

Maintain building-level, group-level and elevator-level intelligence.

Learn separate logical demand profiles from the unified dataset.

Support:

- Load balancing.
- Capacity-aware assignment.
- Dynamic floor zoning.
- Multi-elevator dispatching.
- Coordinated predictive parking.
- Group-specific demand forecasting.
- Dynamic allocation of compatible elevators.

Prevent all idle elevators from unnecessarily clustering at the same predicted high-demand floor.

Allow multiple elevators to respond to a heavily congested floor when justified.

---

# PART X — SENSOR SIMULATION

## 26. Virtual sensor architecture

Implement simulated sensors without requiring physical hardware.

Support:

- Bidirectional doorway people counters.
- Time-of-flight depth sensors.
- Load sensors.
- Lobby occupancy sensors.
- Elevator position sensors.
- Door-state sensors.
- Controller heartbeat signals.

The simulator may know exact passenger counts internally.

The scheduling controller must only receive information permitted by the selected sensor configuration.

## 27. Passenger counting

Track entering and exiting passengers separately.

Estimate cabin occupancy using:

Current occupancy = Previous occupancy + Entering passengers - Exiting passengers.

Handle counting drift and inconsistent observations.

Support reconciliation when reliable empty-cabin observations become available.

Do not equate elevator requests with passenger counts.

## 28. Weight-based estimation

Implement approximate passenger estimation from measured load and configurable average passenger mass.

Simulate realistic variations in passenger mass and cargo.

Do not treat weight-based headcount as exact.

Distinguish:

- Passenger occupancy.
- Weight utilization.
- Physical space utilization.
- Cargo and equipment load.

## 29. Sensor fusion

Combine available sensor measurements to improve occupancy estimation.

Support:

- Measurement noise.
- Missed detections.
- False detections.
- Sensor delays.
- Sensor failures.
- Confidence estimation.
- Measurement reconciliation.
- Bayesian estimation or justified filtering methods.

Compare weight-only, people-counter-only and hybrid estimation against simulation ground truth.

Do not introduce facial recognition or personal identity tracking.

Future real-world implementations should prioritize anonymous counts and privacy-preserving processing.

---

# PART XI — ELEVATOR LIFECYCLE

## 30. Finite-state machine

Implement explicit elevator operational states.

Include:

- Initialization.
- Idle.
- Predictive parking.
- Request assigned.
- Moving upward.
- Moving downward.
- Doors opening.
- Boarding and exiting.
- Doors closing.
- Idle observation.
- Predictive repositioning.
- Scheduled maintenance.
- Out of service.
- Fault detected.
- Recovery.

Define valid transitions and state invariants.

Prevent impossible states such as serving passengers while marked out of service.

## 31. Three-phase operational lifecycle

### Phase 1 — Predictive parking

Position idle elevators at strategically selected floors using predicted passenger demand, service restrictions, elevator availability, expected waiting time and movement cost.

### Phase 2 — Passenger service

Assign eligible elevators to incoming requests.

Transport passengers, update occupancy and record relevant events.

Active passenger service must take precedence over speculative repositioning.

### Phase 3 — Idle observation and repositioning

After completing assigned requests and confirming an empty cabin, enter idle observation.

Use a configurable initial idle threshold of 180 simulated seconds.

Do not immediately return to the predicted parking floor.

During the observation period:

- Remain at the current floor.
- Monitor incoming requests.
- Update demand forecasts.
- Remain available for assignment.

If a valid request is assigned, cancel the idle timer.

If the timer expires, evaluate whether repositioning is worthwhile.

Reposition only when expected future benefits justify the cost.

Otherwise, remain at the current floor.

## 32. Adaptive idle-time optimization

Support configurable minimum, maximum and default idle durations.

Adapt idle duration according to:

- Passenger arrival rate.
- Historical request intervals.
- Predicted demand confidence.
- Current congestion.
- Available elevator count.
- Time of day.
- Repositioning distance.
- Energy cost.

Implement hysteresis, cooldown periods and minimum-benefit thresholds to prevent oscillation and unnecessary movement.

Compare fixed and adaptive idle policies experimentally.

---

# PART XII — MAINTENANCE AND FAULT MANAGEMENT

## 33. Maintenance management

Allow users to manually mark elevators as under maintenance.

Support:

- Scheduled maintenance.
- Maintenance start and end times.
- Maintenance reason.
- Availability history.
- Controlled simulated service withdrawal.
- Authorized restoration.
- Maintenance dashboard.

Exclude unavailable elevators from new assignments and predictive parking.

Redistribute eligible requests among remaining operational elevators.

## 34. Automatic fault detection

Simulate detection of:

- Missing heartbeat.
- Abnormal movement duration.
- Door operation failure.
- Invalid floor readings.
- Sensor communication failure.
- Inconsistent occupancy.
- Unexpected inactivity.
- Invalid load readings.

Distinguish suspected faults from confirmed maintenance.

Do not assume every anomaly is a maintenance event.

## 35. Maintenance-aware learning

Do not interpret zero completed journeys as zero passenger demand.

Continue recording valid passenger requests during elevator unavailability.

Separate:

- Passenger demand.
- Served requests.
- Unserved requests.
- Invalid measurements.
- Maintenance downtime.
- Sensor downtime.
- Elevator availability.

Exclude invalid measurements from training while preserving relevant operational history.

---

# PART XIII — SCHEDULING AND OPTIMIZATION

## 36. Conventional baselines

Implement appropriate baseline scheduling strategies:

- First Come First Served.
- Nearest eligible elevator.
- Collective directional control.
- SCAN-inspired scheduling.
- LOOK-inspired scheduling.
- Fixed lobby parking.
- Last-floor idle parking.

Document any adaptations from disk scheduling algorithms to elevator operation.

## 37. Intelligent scheduling

Implement:

- Demand-aware dispatching.
- Predictive idle parking.
- Congestion-aware assignment.
- Priority-aware scheduling.
- Capacity-constrained optimization.
- Maintenance-aware dispatching.
- Multi-elevator coordination.

Use an explicit normalized multi-objective cost function considering:

- Expected passenger waiting time.
- Passenger journey time.
- Estimated energy consumption.
- Empty travel distance.
- Congestion.
- Fairness.
- Repositioning cost.

Treat access, availability and capacity restrictions as hard constraints rather than optional weighted penalties.

Allow configurable optimization weights.

Consider greedy assignment, cost matrices, Hungarian assignment and model predictive control where their assumptions fit the problem.

Do not claim mathematical optimality without proof or appropriate evidence.

## 38. Context-aware optimization

Adapt default objectives according to building type.

Residential apartments:

- Emphasize idle parking.
- Reduce unnecessary movement.
- Learn recurring household traffic.

Hospitals:

- Emphasize service availability.
- Respect restricted access.
- Support medical transport priorities.
- Coordinate heterogeneous elevators.

Corporate offices:

- Forecast rush-hour demand.
- Manage lunch traffic.
- Dynamically distribute elevator capacity.

Shopping malls:

- Emphasize throughput.
- Manage continuous congestion.
- Prioritize active dispatching over unnecessary idle repositioning.

All defaults must remain configurable.

---

# PART XIV — ANALYTICS AND EXPLAINABILITY

## 39. Analytics dashboard

Provide interactive visualizations for:

- Hourly passenger arrival frequency.
- Daily and weekly demand.
- Floor-wise demand.
- Origin-destination matrices.
- Elevator group demand.
- Passenger categories.
- Waiting-time distributions.
- Cabin occupancy.
- Floor congestion.
- Energy estimates.
- Empty travel distance.
- Maintenance downtime.
- Prediction errors.
- Dataset growth.
- Model adaptation.

Allow filtering by building, elevator, elevator group, floor, date, time range and passenger category.

Provide tooltips and detailed drill-down views.

## 40. Decision explainability

For each important scheduling decision, provide a concise explanation.

Example:

Elevator E2 was assigned to floor 5 because it was eligible, had sufficient capacity, was closer than other available elevators and minimized the estimated passenger waiting cost.

For predictive parking, explain:

- Predicted demand.
- Prediction confidence.
- Current position.
- Proposed parking position.
- Expected benefit.
- Movement cost.
- Idle timer status.
- Reason for moving or remaining stationary.

Do not use an LLM to generate scheduling decisions.

Generate explanations directly from algorithm inputs, evaluated costs and selected actions.

---

# PART XV — EXPERIMENTS AND VALIDATION

## 41. Benchmarking framework

Compare:

1. Conventional scheduling.
2. Fixed parking.
3. Immediate predictive repositioning.
4. Fixed idle-time predictive repositioning.
5. Adaptive idle-time predictive repositioning.
6. Congestion-aware multi-elevator optimization.
7. Maintenance-aware adaptive scheduling.

Use identical passenger demand traces and equivalent initial conditions for fair comparisons.

Use reproducible seeds and multiple independent scenarios.

## 42. Evaluation metrics

Measure:

- Average waiting time.
- Median waiting time.
- P95 waiting time.
- Maximum waiting time.
- Journey duration.
- Throughput.
- Unserved requests.
- Passenger starvation.
- Empty travel distance.
- Repositioning frequency.
- Elevator utilization.
- Estimated energy consumption.
- Decision latency.
- Forecast MAE and RMSE.
- Probabilistic prediction calibration.
- Passenger counting error.
- Maintenance-related service degradation.

Clearly distinguish measured simulation results from real-world validated results.

## 43. Research methodology

Implement:

- Chronological train/test splitting.
- Walk-forward validation.
- Independent held-out traffic scenarios.
- Ablation studies.
- Monte Carlo experiments.
- Sensitivity analysis.
- Confidence intervals.
- Cross-building evaluation.

Prevent data leakage.

Never allow the controller to access future passenger arrivals or hidden simulator ground truth during normal decision-making.

Report negative results and trade-offs.

Do not fabricate performance improvements.

---

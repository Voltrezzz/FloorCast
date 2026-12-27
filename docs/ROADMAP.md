# PART XVII — DEVELOPMENT ROADMAP

## Phase 0 — Architecture and planning

Inspect the environment.

Define requirements, scope, module boundaries, event schemas, mathematical assumptions and acceptance criteria.

Create the project documentation.

Use Astra for critical architectural reasoning if available.

Do not begin large-scale implementation before establishing the architecture.

## Phase 1 — Core elevator simulator

Implement one residential building, one elevator, virtual time, passenger requests, movement, door states and conventional scheduling.

Add deterministic tests.

Verify state-machine correctness.

## Phase 2 — Dynamic building visualization

Implement procedural Three.js geometry, transparent floors, animated elevator cabins, orbiting camera and dashboard layout.

Connect visualization to real simulation events.

Do not use hardcoded animation as a substitute for simulation.

## Phase 3 — Building configuration and passenger generation

Implement editable building presets, floor purposes, basements, occupancy and independent synthetic traffic generation.

Support manual and automatic modes.

## Phase 4 — Dataset infrastructure

Implement structured event storage, automatic collection, data inspection, imports, exports and dataset provenance.

## Phase 5 — Multi-elevator scheduling

Implement multiple elevators, centralized assignment, capacity constraints, service groups and restricted access.

## Phase 6 — Adaptive demand learning

Implement cold-start priors, Bayesian updating, time-dependent demand estimation, uncertainty and online adaptation.

Compare learned forecasts with statistical baselines.

## Phase 7 — Predictive parking

Implement three-phase elevator lifecycle, idle observation, fixed idle thresholds, adaptive thresholds and coordinated repositioning.

## Phase 8 — Maintenance and fault handling

Implement manual maintenance, simulated fault detection, availability management, request redistribution and maintenance-aware data collection.

## Phase 9 — Sensor simulation and congestion

Implement doorway counting, load estimation, lobby occupancy, measurement errors and sensor fusion.

## Phase 10 — Advanced building categories

Expand to hospitals, offices, malls and other building types.

Implement context-aware optimization and heterogeneous elevator profiles.

## Phase 11 — Analytics and benchmarking

Implement experiment runner, comparison dashboards, statistical evaluation and reproducible reports.

## Phase 12 — Hardening and deployment

Review correctness, performance, accessibility, browser compatibility, security, documentation and deployment requirements.

Run full integration tests.

Perform independent architectural and algorithmic review.

Advanced ML or reinforcement learning may be introduced afterward only if justified by experimental evidence.

---

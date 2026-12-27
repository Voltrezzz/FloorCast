# Decision log

## Phase 0 — implemented tooling

- Python 3.12 and Node 24 were available in Cloud. Use pinned uv with uv.lock and npm ci with package-lock.json. Keep caches in ignored .tools because the home cache was read-only. Container tags track compatible patches. Repeatability covers locked packages, not a byte-identical OS.
- Use draft-07 JSON Schema with Python jsonschema and TypeScript Ajv for the first observable event. Two validators share examples to detect cross-language drift. The extra test dependency buys early feedback on the API boundary.

## Phase 0 — proposed for owner review

- Use a single SimPy writer and a separate visible stream. Explicit ordering and replay simplify debugging. Throughput per run is limited by that writer. Parallelize independent experiments first.
- Use integer virtual milliseconds, a closed conventional hall-call projection and FCFS first. Validate ordering and floor constraints in the domain layer. The initial uniform travel fixture is a testing assumption.
- Keep versions and event prefixes for recovery. Start with deterministic replay, adding checkpoint acceleration after equivalence tests. PostgreSQL is required before durable hosted use. Authentication provider, realistic calibration, fault evacuation rules, optimization weights and service sizing remain open.

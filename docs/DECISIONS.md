# Decision log

## Phase 0 — implemented tooling

- Python 3.12 and Node 24 were available in Cloud. Use pinned uv with uv.lock and npm ci with package-lock.json. Keep caches in ignored .tools because the home cache was read-only. Container tags track compatible patches. Repeatability covers locked packages, not a byte-identical OS.
- Use draft-07 JSON Schema with Python jsonschema and TypeScript Ajv for the first observable event. Two validators share examples to detect cross-language drift. The extra test dependency buys early feedback on the API boundary.

## Phase 0 — approved foundation

- Use a single SimPy writer and a separate visible stream. Explicit ordering and replay simplify debugging. Throughput per run is limited by that writer. Parallelize independent experiments first.
- Use integer virtual milliseconds, a closed conventional hall-call projection and FCFS first. Validate ordering and floor constraints in the domain layer. The initial uniform travel fixture is a testing assumption.
- Keep versions and event prefixes for recovery. Start with deterministic replay, adding checkpoint acceleration after equivalence tests. PostgreSQL is required before durable hosted use. Authentication provider, realistic calibration, fault evacuation rules, optimization weights and service sizing remain open.

## Phase 1 — headless implementation

- SimPy orders timeouts. A stable stage sort handles ties. A marker at the requested horizon lets the clock drain same-time work including service callbacks. SimPy's numeric run limit would exclude events exactly at that instant.
- Capacity one permits a non-preemptive FCFS queue. Private IDs can contain hints, so the engine assigns opaque call IDs in observed order. A separate lookup joins an assignment to the rider. This prevents both private labels and advance bookings from affecting priority.
- Reset starts an empty fixture. Replaying the same manual inputs makes execution reproducible without storing a duplicate command log. Timed faults, multi-car eligibility and durable replay belong to later gates.

## Phase 2 — visualization

- Use a single in-process monotonic ticker and isolated browser sessions with same-origin controls. This provides repeatable independent demos. Multiple workers, durable storage, user identities and hosted permissions need later gates.
- Send bounded full snapshots. The additional bandwidth buys simple recovery after lost updates, including mid-trip reconnects. The 32-entry log is a view, with history storage planned in Phase 4.
- Use an orthographic, procedurally drawn React Three Fiber model. Batch structural outlines and load WebGL code only for the 3D view. A horizontal label overlay preserves readability. A separate 2D elevation covers missing WebGL and slower hardware.
- Keep the approved L0–L2 trip as the initial paused run. L0 is labelled Lobby and L1–L2 Residential. Cabin positions use uniform floor travel time from the engine. Architectural dimensions, balconies and stairs are illustrative. Adaptive metrics and predictions depend on later phases.

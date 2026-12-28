# Resume FloorCast

**Phase 5 implemented on main** from 7512aad. Stop at the Phase 5 boundary. Check git status, git log, repository visibility and GitHub Actions before continuing. Use the owner's direct main workflow without a PR. Verify permission before publishing to a public remote.

**Run** — use Python 3.12, Node 24 and Chrome or Chromium. Run bash scripts/setup.sh on a fresh checkout, bash scripts/check.sh, then .venv/bin/python -m uvicorn floorcast.api:app --port 8100. Use Building and demand → Elevator fleet for 1–4 configurable cars. The default is the original single-car trip. Use .venv/bin/python -m scripts.compare_dispatch to reproduce the nine policy runs.

**Dependencies** — floorcast/config.py defines immutable scenarios. demand.py generates independent arrivals. simulation.py checks eligibility, emits opaque calls, applies assignments and advances each car. dispatch.py ranks only tickets and idle summaries. viewer.py supplies motion intervals to web/Model.tsx and Blueprint.tsx. storage.py migrates SQLite v1 to v2, persists manual inputs and verifies replay. Keep retained databases backed up. Imported observations in datasets.py stay outside dispatch.

**Acceptance** — tests/test_dispatch.py covers timing ties, constrained assignments, simultaneous releases, access, urgency, aging, no eligible car, matching against exhaustive search and identical seeded demand. tests/test_storage.py verifies multi-car restart. e2e/viewer.spec.ts checks editing, access, positions, telemetry and return to FCFS. See PROGRESS.md for results and limits.

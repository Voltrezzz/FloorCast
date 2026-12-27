# Resume FloorCast

**Phase 4 complete. Await Phase 5 authorization.** Use main in private Voltrezzz/FloorCast per the owner's direct-to-main workflow. Phase 4 began at 1bad696. Find the current checkpoint with `git log -1 --format=%H -- docs/HANDOVER.md`. Verify the working tree and main CI before editing.

**Run** — use Python 3.12, Node 24 and Chrome or Chromium. From the checkout run bash scripts/setup.sh and bash scripts/check.sh, then serve with .venv/bin/python -m uvicorn floorcast.api:app --port 8100. The single-worker server defaults to .floorcast/archive.sqlite3. Set FLOORCAST_DATABASE to a retained file for local data recovery, or use :memory: for isolated tests. Keep backups outside a disposable workspace and credentials outside Git.

**Boundaries** — floorcast/config.py and demand.py define seeded inputs. simulation.py projects arrivals into opaque observed calls. viewer.py records state and collects internal and public event batches. storage.py saves and verifies the deterministic replay. datasets.py maps and validates external observations, with preview and archive APIs in archive_api.py. web/Archive.tsx is the browser UI. Imported datasets remain outside dispatch. See ARCHITECTURE.md, DATA_SCHEMA.md and DECISIONS.md.

**Checks and risks** — see PROGRESS.md. Covered paused/running restart, continuation, rollback, inconsistent history, cross-session isolation, invalid dates, CSV/JSON/XLSX round-trips, browser preview and archive. Durable app writes are local SQLite only. Access uses the private browser session cookie. Hosted backends require authenticated ownership and PostgreSQL. No known failing phase checks.

**Next after approval** — review eligibility, ownership and request reassignment under Phase 5 with Astra Medium. Then use Sol High on main. Start with a failing deterministic simultaneous-call test involving two eligible cars, and a second case where no car can serve the restricted origin. Preserve the single-car replay and data schema. Implement centralized assignment and compare nearest eligible and directional policies using identical observed arrivals. Stop at the Phase 5 gate.

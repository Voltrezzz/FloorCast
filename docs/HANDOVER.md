# Resume FloorCast

**Phase 3 complete. Await Phase 4 authorization.** Use main in the private Voltrezzz/FloorCast repository. The owner requested direct commits to main. Phase 2 checkpoint 3b83ac8 was fast-forwarded to main before implementation. Resolve the Phase 3 commit with `git log -1 --format=%H -- docs/HANDOVER.md`. Check local state and main CI before continuing.

**Run** — use Python 3.12, Node 24 and Chrome or Chromium. Run bash scripts/setup.sh when setting up dependencies and bash scripts/check.sh for verification. Serve the built dashboard with .venv/bin/python -m uvicorn floorcast.api:app --port 8100. Use one worker. Open Building and demand, add a parking basement, set capacity and choose a traffic mode. Apply, play, and export the scenario JSON for reuse.

**Boundaries** — floorcast/config.py defines immutable scenario inputs. demand.py generates private seeded trip intents independently of dispatch. simulation.py owns arrivals, virtual time and car state. viewer.py accounts for groups and configuration revisions. api.py accepts and validates scenario updates. web/ScenarioEditor.tsx provides edits and JSON import/export. web/Model.tsx and Blueprint.tsx draw the configured floors. See DECISIONS.md, DATA_SCHEMA.md and THEORY.md.

**Tests and limits** — see PROGRESS.md and main CI. A scenario replacement starts a fresh run. Reset retains the configuration and seed. The temporary session is the scope of revisions, recent events and metrics. One cabin, no durable datasets yet. Expose only observed hall calls to the policy.

**Next after approval** — use Sol Medium on main. Read docs/IMPLEMENTATION_PLAN.md, DATA_SCHEMA.md and FEATURES.md Part VII. Begin Phase 4 with tests for transactionally saving a scenario revision, run and ordered observed events and replaying them after a restart. Preserve the private versus observable event boundary. Add ingestion with preview, schema validation, provenance and duplicate handling, then import/export integration. Stop at the Phase 4 gate.

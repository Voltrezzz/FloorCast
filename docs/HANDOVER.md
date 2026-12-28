# Resume FloorCast

**Release checkpoint** Phase 12 implementation c714375 and checkpoint 3e1814a are on public main. No Phase 13 is defined. Use `git log -1 --oneline` and `git status -sb` to identify the current release.

**Continuity** The owner explicitly authorized public source publication and updating the Pages replay. This supersedes earlier private-source instructions for this release. Use Voltrezzz/FloorCast on main without PRs. Pushes to main trigger CI and Pages. Keep data, credentials and runtime databases separate from the public repository.

**Run** Use Python 3.12, Node 24, Chromium and the README commands. bash scripts/setup.sh installs pinned packages. Set FLOORCAST_TEST_POSTGRES only to a disposable PostgreSQL 16 database before bash scripts/check.sh and bash scripts/check-hosted.sh. Otherwise three PostgreSQL tests skip. The latter script uses OpenSSL and curl. For local SQLite use .venv/bin/python -m uvicorn floorcast.api:app --port 8100 after building. Never publish this unprotected development mode.

**Design** floorcast/operator_access.py gates HTTP roles, origins, stream tickets and mutation keys. api.py owns one worker. postgres.py and postgres.sql back the existing Archive and enforce exclusive access. storage.py replays inputs and compares events and model state. web/session.ts, Archive.tsx and Benchmarks.tsx send request keys. CI configuration lives in .github/workflows/ci.yml. See CLOUD.md for the direct connection and HTTPS requirements.

**Validation** 202 Python, 13 frontend, 14 live browser tests, one static browser test, both builds, static checks, local HTTPS/WSS and PostgreSQL recovery passed. Verified a dump restore to a disposable database. Fixed keyboard focus loss, stale WebSocket authorization, competing writers, missing model detection and duplicate commands. See PROGRESS.md for audit details and limitations. No known failing local test. Browser identity is session-based and PostgreSQL is synchronous. Production backend performance remains unverified.

**Next handover prompt** Check GitHub Actions on the latest main commit and the static Pages replay. The independent Astra 6.3 Medium audit is complete. For a live backend, use Sol High and obtain explicit approval for target hosting, external rollout and any charges before provisioning. Follow CLOUD.md with one worker, retained PostgreSQL and HTTPS. Verify backup recovery and authentication on the actual host. No further feature work authorized.

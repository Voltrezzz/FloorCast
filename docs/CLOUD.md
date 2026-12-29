# Cloud operations

Commits and CI on the GitHub main branch are the durable development record. From a phone use Codex Cloud to assign a documented task on main and review CI in GitHub. On a college or personal machine open main in Codespaces. Sign out on shared devices. No home machine is needed. Rebuild dependencies with the README commands. The container requires Microsoft Container Registry and GHCR. Setup needs PyPI, files.pythonhosted.org and registry.npmjs.org.

For Codex Cloud select the FloorCast checkout and use the following setup from its root. Update the checkout to the latest main before starting a new task.

```sh
bash scripts/setup.sh
bash scripts/check.sh
```

Run the check script before pushing to main and monitor the verify workflow after pushing. Use pull requests when the owner asks for one. Keep Actions read-only and run tests without secrets. Use platform secret stores, ignore local .env files and rotate exposed values. Never put secrets in a client bundle, logs, checkpoints or PR.

## Deployment targets for later gates

| Service | Compute and operational limits | Potential charges |
|---|---|---|
| Codespaces, Actions and Codex | Start with a small Linux workspace, Python 3.12, Node 24. Stop idle workspaces. CI uses hosted Linux. | CPU hours, storage, private runner minutes and agent allowance are separate. |
| Vercel or equivalent | Build the future Vite client with npm ci and npm run build, publish dist. Use HTTPS/WSS and public API origin only. WebGL runs on device with lightweight fallback. | Build quotas, bandwidth, plan eligibility and transfer. |
| Render or equivalent | One ASGI worker initially, one writer per simulation. Support sleep, cold starts, interrupted sockets and bounded batches. Profile CPU per event and peak queue memory before sizing. No GPU required for initial models. | Always-on instances, background workers, RAM, CPU, logs and egress. |
| Neon or equivalent | Backend-only DATABASE_URL via secrets, verified TLS, least privilege and bounded pool. Expect cold starts, connection limits and finite restore windows. Test backups and restore. | Compute time, storage, retained history, backups and transfer. |

Start within available free allowances. Confirm current limits and spending caps before provisioning. Obtain explicit approval before paid activity or external deployment. Agent usage is a development expense. Forecasting, control and optimization run locally in the application process with conventional algorithms and no LLM calls.

Use SQLite for local and private development on retained storage. Hosted operation requires PostgreSQL. Use separate role credentials and browser profiles. The current worker isolates archives by browser session, not by a shared organization or building account. Building-level permissions and individual account revocation remain prerequisites for broader multi-user hosting.

## GitHub Pages replay

The GitHub Pages workflow builds an interactive replay of a six-level residential scenario with two cars moving at different speeds. It generates snapshots from a fresh Python viewer every 100 simulated milliseconds using scripts/pages_replay.py and publishes only the static build. The replay supports the 3D camera, 2D elevation, and play, pause, reset and speed controls. Live requests, building edits and the private archive require the FastAPI server.

A repository admin can select **GitHub Actions** as the Pages source in **Settings → Pages** when the existing GitHub plan supports it. Check repository visibility separately. A public repository exposes committed source code as well as the Pages build. With authorization, push to main or run the **GitHub Pages** workflow manually. The deploy job reports the site URL if GitHub accepts the deployment.

Run `bash scripts/build-pages.sh` after the normal setup to create dist-pages. Run `npx playwright test -c playwright.pages.config.ts` to check playback without an API server. The standard app continues to use the normal Vite build and backend.

## Phase 12 hosting runbook

Use a single HTTPS origin for the live app. The existing FastAPI server serves the Vite dist directory, HTTP API and WebSocket. This keeps session cookies and origin checks on one host. A static-only host can still run the separate Pages replay. No service is provisioned by these instructions.

1. Obtain approval for the target and its costs. Verify source visibility and publishing triggers. Use a dedicated, empty PostgreSQL 16 database with a login restricted to its own schema. Use a direct connection with server certificate verification, e.g. sslmode=verify-full and a trusted CA. Transaction pooling is incompatible with session locks. No SQLite migration runs automatically. Keep backups separate and test restoration into a disposable database.
2. Build from the lockfiles with Python 3.12 and Node 24. In a dedicated production checkout run `bash scripts/build-hosted.sh`. Retain floorcast/postgres.sql and both root lockfiles with the server. No runtime Node service, GPU or external model API is needed.
3. In the host secret manager set FLOORCAST_ENV=production, DATABASE_URL, FLOORCAST_ORIGIN (exact public HTTPS origin without a trailing slash) and FLOORCAST_ADMIN_PASSWORD. Generate a distinct random password of at least 20 characters for each enabled login. Optional FLOORCAST_OPERATOR_PASSWORD, FLOORCAST_EDITOR_PASSWORD and FLOORCAST_VIEWER_PASSWORD enable limited accounts. Never set these as Vite variables. Restart the worker after rotation.
4. After rollout approval run `bash scripts/start-hosted.sh` behind the host's HTTPS proxy. Preserve Host, upgrade WSS, redirect plaintext HTTP at the edge and trust forwarded headers only from the provider's verified proxy addresses. Configure request size limits, login throttling and log retention there. Use TCP health checks. Stop the old worker before starting its replacement. The database lock refuses overlap. Expect a short interruption.
5. Check an unauthenticated request receives 401, verify login and live connection, pause a trip, export a report, restart the service, and reconnect with the same browser profile. Compare event prefix, timestamp and report. If a checkpoint mismatch occurs, stop writes, retain logs and restore a verified backup into a separate database before investigating. Do not bypass replay checks.

**Access model** HTTP Basic uses usernames admin, operator, editor and viewer. Each authenticated browser can read its own session. Operator controls simulation, configuration and experiments. Editor previews, imports and archives data. Viewer has read-only API access. Admin has all actions. Privilege changes require the host secret manager. Individual browser cookies scope building history and reports. These accounts are suitable for a private research workspace. There is no shared-building directory, per-person identity, SSO or remote logout. Some controls remain visible to limited roles and the API refuses unauthorized submissions. Use a private browser window on shared computers and close it afterward. Use exports for moving data between devices.

**Limits** A single synchronous database connection simplifies consistency but a slow query can delay all viewers. Connection setup and statements have ten-second limits, with a three-second lock timeout. Reconnection occurs on a subsequent operation after a broken connection. Inspect saved state before resubmitting. No automatic retry of ambiguous writes. Keep the backend and database near each other. Snapshots may lose the most recent unsaved clock ticks after a crash. Background simulation pauses during downtime. Monitor CPU, memory, database size, audit history, egress and provider sleep behavior. The local tests do not establish cloud latency, concurrency capacity or service availability.

## Live hosting commands

Use a separate build checkout with Python 3.12 and Node 24. Run `bash scripts/build-hosted.sh` for the locked production Python environment and dashboard. This excludes development Python packages. Keep the virtual environment and project together at their build path. Start with `bash scripts/start-hosted.sh` using the production secrets above and host-provided PORT. Use the platform's internal reverse proxy for TLS and WebSocket upgrades. Configure FORWARDED_ALLOW_IPS with only verified proxy addresses or CIDRs (default loopback). The launcher rejects wildcard trust and requires explicit sslmode=verify-full for a network PostgreSQL URL. Install the trusted root certificate and specify sslrootcert as appropriate. Local socket tests do not exercise database TLS.

Use one replica. The launcher binds to all interfaces unless FLOORCAST_BIND is set. Restrict inbound connections to the proxy. Avoid rolling overlap because only one process can hold the database lock. Verify provider cold start, persistent backups and restore, spending caps and resource limits before using real data. No hosted database, public live endpoint or paid plan is created by these scripts.

**Moving between devices** Export JSON in Building and demand, then use Import JSON and restart in the second authenticated browser. This transfers the building and simulation settings only. Each device retains its own private archive. A reconnect from the same browser can restore its saved run. Never copy browser cookies or credentials to transfer state. A centrally shared live session would require a separate identity and authorization design.

## Rehearse a backup restore behind a proxy

After setup and `npm run build`, run `bash scripts/check-staging.sh` as a non-root user on an isolated Linux machine. It needs Nginx, OpenSSL, curl, Playwright Chromium and matching PostgreSQL client and server binaries with TLS support on PATH. The verified rehearsal used PostgreSQL 17.12 and Nginx 1.26.3. Reserve loopback ports 8144, 8145, 15444 and 15445. Use a private, short TMPDIR path without spaces. There is no dependency on a provider account or production credentials.

The script initializes two temporary PostgreSQL clusters in sequence, a one-day certificate and two browser sessions. The worker receives an application-only database password file. The rehearsal administrator uses a different file under the same disposable OS account. It starts the production launcher with a dedicated, non-superuser schema owner. Nginx terminates HTTPS and forwards upgrades and the original Host to the single worker. Curl pins the test certificate. Chromium accepts the disposable certificate only in the test context. PostgreSQL uses SCRAM and verify-full. The drill checks the worker connection in pg_stat_ssl and its advisory lock.

The acceptance sequence is as follows.

1. Pause one trip and save a two-policy study. Open a second mobile-sized browser session. Verify that it cannot retrieve the first run or study.
2. In the second session dispatch two cars with two passengers each, one from floor 0 to 2 and the other in reverse. Use hybrid mode with automatic demand set to zero. The 15-second travel time per floor leaves time to stop the worker while both cars are occupied.
3. Require the worker to acknowledge shutdown, take a logical backup, and stop the original cluster. Start a fresh cluster on a different port. Check the PostgreSQL system identifiers differ. Recreate the application login with a fresh password because a single-database dump excludes roles. Restore the database in one transaction.
4. Start the same production build against the new database. Check session isolation, the exact paused snapshot, event log, forecast, archive and study. Require both recovered cars to be paused mid-trip at or after the last observed virtual instant. Resume and confirm that four riders exit at the opposite ends, both cars are empty and nobody is waiting or unserved. Also complete the original paused trip.

The clusters share a test machine and test certificate. This checks logical portability across clusters. It does not exercise a provider outage, an independent storage failure or loss of the entire machine. The temporary directory is removed on normal exit. Treat any interrupted test directory as sensitive because it may contain password files, browser cookies and a database backup.

For external staging, separately validate a real certificate chain, provider routing, retention limits, account permissions, independent backups and recovery into a separate cluster. Confirm that the provider supports stopping the active worker before its replacement takes the writer lock. Verify the application's behavior after provider sleep. Check quotas for compute hours, storage and network egress. Keep any paid activation and public rollout subject to approval.

## Worker lifecycle and operating limits

- On planned replacement, allow the ASGI lifespan shutdown handler to finish before starting the next worker. It stops the ticker and checkpoints running sessions as paused at the latest processed instant. The initial launch still needs the exclusive database lock. Forced termination, a failed checkpoint or a provider timeout can lose unsaved ticks. Check logs for checkpoint errors. Avoid blindly repeating mutations.
- On a database interruption, wait for connectivity, reconnect the same browser and compare the archive with the last acknowledged state. A failed save evicts that in-memory session. A broken connection can be reopened on a subsequent operation. The worker does not retry ambiguous writes. Do not disable cursor checks to force recovery.
- Each worker admits 100 in-memory sessions. A connected socket or valid owner-scoped request refreshes activity. After more than 30 minutes of inactivity the worker pauses and evicts the session. Returning with the same cookie can recover its durable history. The limit is an admission bound, not a capacity estimate.
- Hosted benchmarks run one subprocess at a time, with a 60-second timeout, at most 30 trials including healthy controls, and at most 120 simulated minutes per trial. An overlapping request receives 429. Use the CLI for longer studies. The synchronous database connection remains a source of latency across viewers. Profile on the approved target before sizing.

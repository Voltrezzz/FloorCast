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

Phase 4 uses SQLite for local and private development. Point FLOORCAST_DATABASE at a retained disk when available and back up the database separately from Git. Export datasets before deleting an ephemeral workspace. Hosted writes require durable PostgreSQL and the recovery tests in DATA_SCHEMA.md. Authorize every command and WebSocket subscription on the backend by building and role. Viewers read projections, operators control runs, dataset editors change datasets and administrators change privileges. Default deny, validate origins, audit mutations, use idempotency keys and test unauthorized, cross-building and replay attempts. These are future release gates. Phase 0 exposes no service.

## GitHub Pages replay

The GitHub Pages workflow builds an interactive replay of the standard synthetic residential trip. It generates snapshots from a fresh Python viewer and publishes only the static build. The replay supports the 3D camera, 2D elevation, and play, pause, reset and speed controls. Live requests, building edits and the private archive require the FastAPI server.

A repository admin can select **GitHub Actions** as the Pages source in **Settings → Pages** when the existing GitHub plan supports it. Check repository visibility separately. A public repository exposes committed source code as well as the Pages build. With authorization, push to main or run the **GitHub Pages** workflow manually. The deploy job reports the site URL if GitHub accepts the deployment.

Run `bash scripts/build-pages.sh` after the normal setup to create dist-pages. Run `npx playwright test -c playwright.pages.config.ts` to check playback without an API server. The standard app continues to use the normal Vite build and backend.

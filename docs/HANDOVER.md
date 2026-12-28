# Resume FloorCast

## Current checkpoint

The engineering correction at de3e3e6 follows the public release at 9ac6fce. Forecast calibration was frozen at d57abf6 and implemented at e3a84de. Field collection and coverage checks were added at 6ce5c70. Cloud checkpoint integrity and profiling are at b9ff4f7. Hosting scripts and phone transfer are at 9d21670. The isolated TLS proxy and backup rehearsal is at bf2a1b6. The documentation commit follows it. The implementation and research commits are on local main. Run `git log -1 --oneline -- docs/HANDOVER.md` and `git status -sb` to identify the checkpoint. Public main still serves the prior static replay. No hosted Python or PostgreSQL has been provisioned. Existing pushes to main trigger CI and Pages, so verify rollout authorization before publishing the correction.

## Run and verify

Use Python 3.12 and Node 24. Run `bash scripts/setup.sh` and `bash scripts/check.sh`. For full backend coverage set FLOORCAST_TEST_POSTGRES to a disposable PostgreSQL 16 database and run `bash scripts/check-hosted.sh` after the full checks. Run `bash scripts/build-pages.sh` and `npx playwright test -c playwright.pages.config.ts` for static playback. The latest checkpoint passed 236 Python, 13 frontend, 17 live browser and one Pages test. Local HTTPS and secure WebSockets also passed.

After building, start the local dashboard with `.venv/bin/python -m uvicorn floorcast.api:app --port 8100`. Under Building and demand, choose Shared-car collective in Cabin sharing and apply. Historic configurations omit the engine field and continue on legacy service. Select Predictive · 1/5/15 minutes for the research parking policy. Keep local development bound to loopback.

## Research and review

Read RESEARCH_AUDIT.md, EXPERIMENTS.md and PROGRESS.md. Use `.venv/bin/python -m scripts.validate_research OUTPUT_DIR` for fixed paired studies, and `.venv/bin/python -m scripts.validate_horizons` for forecast diagnostics. Research reports preserve inputs and paired results. The independent review confirmed the corrected cabin sensor load and final-door drain. The horizon policy made zero moves in the 100 trials and matched collective service. All legacy saved trials reproduced. See the experiment report for scope and comparisons.

## Forecast checkpoint

Run `.venv/bin/python -m scripts.calibrate` to reproduce 80 seven-week synthetic trials. Two runs at e3a84de matched byte for byte. Study the calibration protocol and CSV contract at the end of EXPERIMENTS.md. The command uses floorcast/calibration_input.py for exposure and floorcast/calibration.py for chronological selection and intervals. See tests/test_calibration.py for missing minutes, invalid imports and held-out leakage checks. The independent review's three findings were reproduced and fixed. See PROGRESS.md for interview questions and trade-offs.

The weekly candidate won the 15-minute repeating office comparison but failed after the peak moved. Actual coverage dropped to 70.9%. Keep selection offline. No real observation export or coverage log was present. Synthetic study results cannot establish service improvement.

## Latest staging checkpoint

The isolated staging drill passed through the production launcher with a disposable PostgreSQL 17.12 database, a real Nginx reverse proxy, browser recovery and a new write after restore. Study scripts/check-staging.sh and scripts/check-staging.mjs. Use the dependencies and port assignments in CLOUD.md. No active database or credentials from the rehearsal are required to resume.

External staging remains blocked. This environment's proxy returned HTTP 403 for the Render and Neon APIs. No credentials for either were configured in the workspace. GitHub Actions secret and variable listings returned HTTP 403, so repository secret availability is unknown. Confirm current release authorization before publishing. For an approved deployment, use the cloud environment's allowed domains and secret manager, verify a direct PostgreSQL connection and proxy trust settings, and repeat the recovery checks on an isolated hosted database. Never paste tokens into chat or commit credentials.

## Cloud checkpoint and next action

Local validation completed on main. Read CLOUD.md for scripts/build-hosted.sh and scripts/start-hosted.sh. The launcher was verified on loopback with a disposable PostgreSQL database. Independent review uncovered a stale replacement bug, now covered by tests/test_storage.py. See EXPERIMENTS.md for local delay measurements. Browser profiles can transfer configurations but retain independent private runs.

Next, with approval for an actual provider and costs, use Sol High to verify the direct database connection, proxy and backup restore on staging. Check WSS, restart recovery, provider inactivity and interactive latency under realistic demand. Use Astra Medium for independent recovery review. No provider or production database has been configured. Keep the field study pending genuine observations.

## Field checkpoint

The owner has no building records yet. The field workflow is tested using generated inputs only. Read FIELD_STUDY.md and use docs/field-templates/ outside Git. The new Study ZIP action exports a full dataset and scenario snapshot. See floorcast/field_study.py and tests/test_field_study.py for exposure checks. A seven-version generated CSV study passed the CLI, all 80 synthetic runs matched the prior checkpoint, and independent review findings were fixed. See PROGRESS.md for limitations and interview questions.

No numbered roadmap phase remains. Use Sol High for the first authorized study. Freeze seven weekly windows, gather de-identified calls and independent uptime from the matching building, and run the documented command with --check-only. Verify archive row counts, input alignment, exposure and fallback blocks. Record departures from the frozen plan. Score and compare input digests before an Astra Medium review of bias, MAE, interval coverage and leakage. No genuine building claims or live selector until the evidence is available and a separate paired service study is reviewed. Hosted database latency and public rollout remain separate tasks.

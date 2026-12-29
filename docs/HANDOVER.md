# Resume FloorCast

## Current checkpoint

Correction Phase 10 local engineering completed on main. Session fixes 39173d6, recovery drill 5a76506 and the following documentation checkpoint are unpublished. Run `git log -3 --oneline` and `git status -sb`. Pushing main triggers public Pages deployment. The last verified public Pages replay was 738ad3f. No external interactive service was deployed.

**Evidence** Read PROGRESS.md, CLOUD.md and the Phase 10 section of EXPERIMENTS.md. Study floorcast/api.py, tests/test_session_lifecycle.py and scripts/check-staging.mjs. Checkpoint completion, shutdown, archive activity, experiment admission and two-browser backup recovery were tested. PostgreSQL writes remain synchronous. Provider uptime, real TLS, private backups, resource limits and independent cluster recovery need an approved host before rollout. Never publish credentials or private study inputs.

**Next task when Phase 11 is authorized** Use Sol High for field validation and consult Astra 6.3 Medium for statistical review if needed. Start at docs/FIELD_STUDY.md, docs/field-templates/, floorcast/calibration_input.py and scripts/calibrate.py. No genuine records were available at this checkpoint. Verify authorization, de-identification and independent monitoring coverage for seven matching weekly windows before scoring. Preserve the frozen validation and calibration splits. Without actual observations limit work to acquisition readiness and report the field gate as blocked. Keep automatic selection disabled.

## Run and verify

Use Python 3.12 and Node 24. Run `bash scripts/setup.sh` and `bash scripts/check.sh`. For full backend coverage set FLOORCAST_TEST_POSTGRES to a disposable PostgreSQL 16 database and run `bash scripts/check-hosted.sh` after the full checks. Run `bash scripts/build-pages.sh` and `npx playwright test -c playwright.pages.config.ts` for static playback. See the first entry in PROGRESS.md for current validation results.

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

The original roadmap is complete. The correction phases above are separate. Use Sol High for the first authorized study. Freeze seven weekly windows, gather de-identified calls and independent uptime from the matching building, and run the documented command with --check-only. Verify archive row counts, input alignment, exposure and fallback blocks. Record departures from the frozen plan. Score and compare input digests before an Astra Medium review of bias, MAE, interval coverage and leakage. No genuine building claims or live selector until the evidence is available and a separate paired service study is reviewed. Hosted database latency and public rollout remain separate tasks.

# Resume FloorCast

## Current checkpoint

Correction Phase 2, multi-car visualization, on local main. Phase 0 verified GitHub main and Pages at 6d6f277. Phase 1 added v3 split reporting and transfer checks at 176043b and 8dc478f. Phase 2 trace and snapshot correction is at ef12d3f. Elevation alignment is at cab099f and the Pages build is at 323e61f. Use `git log -3 --oneline` and `git status -sb` for the latest checkpoints. Pushing main publishes the source and triggers Pages. Check authorization before publishing. A hosted Python backend and PostgreSQL remain pending.

**Scope and evidence** The local Pages build now records two opposite-direction cars and an intermediate pickup. Inspect scripts/pages_replay.py, tests/test_pages_replay.py, web/Blueprint.tsx, web/Model.tsx, e2e/elevation.ts and e2e/motion.spec.ts. Floor counters leaked across retained snapshots until floor records were copied. The elevation's car centers were 0.07 floors low. Use actual row centers and the server motion intervals for verification. See EXPERIMENTS.md for the timed example, controlled socket fixture and sensor-delay comparison. See PROGRESS.md for test outcomes. No motion policy or demand model change.

**Next task when Phase 3 is authorized** Use Sol Medium. Inspect floorcast/profiles.py, floorcast/config.py, floorcast/demand.py, tests/test_profiles.py and the building editor. Check all seven existing presets against fixed-seed schedule, access, population and manual, automatic and hybrid requirements. Test configuration export and re-import for equivalent demand and distinguish genuine gaps from missing coverage. Preserve existing scenarios. No specialist needed by default.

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

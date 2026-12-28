# Resume FloorCast

## Current checkpoint

The engineering correction follows the public release at 9ac6fce. The implementation and research commits are on local main. Run `git log -1 --oneline -- docs/HANDOVER.md` and `git status -sb` to identify the checkpoint. Public main still serves the prior static replay. No hosted Python or PostgreSQL has been provisioned. Existing pushes to main trigger CI and Pages, so verify rollout authorization before publishing the correction.

## Run and verify

Use Python 3.12 and Node 24. Run `bash scripts/setup.sh` and `bash scripts/check.sh`. For full backend coverage set FLOORCAST_TEST_POSTGRES to a disposable PostgreSQL 16 database and run `bash scripts/check-hosted.sh` after the full checks. Run `bash scripts/build-pages.sh` and `npx playwright test -c playwright.pages.config.ts` for static playback. The correction passed 212 Python, 13 frontend, 16 live browser and one Pages test. Local HTTPS and secure WebSockets also passed.

After building, start the local dashboard with `.venv/bin/python -m uvicorn floorcast.api:app --port 8100`. Under Building and demand, choose Shared-car collective in Cabin sharing and apply. Historic configurations omit the engine field and continue on legacy service. Select Predictive · 1/5/15 minutes for the research parking policy. Keep local development bound to loopback.

## Research and review

Read RESEARCH_AUDIT.md, EXPERIMENTS.md and PROGRESS.md. Use `.venv/bin/python -m scripts.validate_research OUTPUT_DIR` for fixed paired studies, and `.venv/bin/python -m scripts.validate_horizons` for forecast diagnostics. Research reports preserve inputs and paired results. The independent review confirmed the corrected cabin sensor load and final-door drain. The horizon policy made zero moves in the 100 trials and matched collective service. All legacy saved trials reproduced. See the experiment report for scope and comparisons.

## Next

No numbered roadmap phase remains. Use Sol High for representative-data calibration and for rollout verification when approved. A weekly baseline won the synthetic 15-minute count comparison with four prior weeks. Verify available history, calibration and transferability before introducing live model selection. Use Astra Medium for independent review. Consult CLOUD.md for hosting requirements and profile network database delay on the selected service before optimizing persistence.

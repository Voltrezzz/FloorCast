# Resume FloorCast

## Current checkpoint

The engineering correction at de3e3e6 follows the public release at 9ac6fce. Forecast calibration was frozen at d57abf6 and implemented at e3a84de. The documentation commit follows it. The implementation and research commits are on local main. Run `git log -1 --oneline -- docs/HANDOVER.md` and `git status -sb` to identify the checkpoint. Public main still serves the prior static replay. No hosted Python or PostgreSQL has been provisioned. Existing pushes to main trigger CI and Pages, so verify rollout authorization before publishing the correction.

## Run and verify

Use Python 3.12 and Node 24. Run `bash scripts/setup.sh` and `bash scripts/check.sh`. For full backend coverage set FLOORCAST_TEST_POSTGRES to a disposable PostgreSQL 16 database and run `bash scripts/check-hosted.sh` after the full checks. Run `bash scripts/build-pages.sh` and `npx playwright test -c playwright.pages.config.ts` for static playback. The latest checkpoint passed 222 Python, 13 frontend, 16 live browser and one Pages test. Local HTTPS and secure WebSockets also passed.

After building, start the local dashboard with `.venv/bin/python -m uvicorn floorcast.api:app --port 8100`. Under Building and demand, choose Shared-car collective in Cabin sharing and apply. Historic configurations omit the engine field and continue on legacy service. Select Predictive · 1/5/15 minutes for the research parking policy. Keep local development bound to loopback.

## Research and review

Read RESEARCH_AUDIT.md, EXPERIMENTS.md and PROGRESS.md. Use `.venv/bin/python -m scripts.validate_research OUTPUT_DIR` for fixed paired studies, and `.venv/bin/python -m scripts.validate_horizons` for forecast diagnostics. Research reports preserve inputs and paired results. The independent review confirmed the corrected cabin sensor load and final-door drain. The horizon policy made zero moves in the 100 trials and matched collective service. All legacy saved trials reproduced. See the experiment report for scope and comparisons.

## Forecast checkpoint

Run `.venv/bin/python -m scripts.calibrate` to reproduce 80 seven-week synthetic trials. Two runs at e3a84de matched byte for byte. Study the calibration protocol and CSV contract at the end of EXPERIMENTS.md. The command uses floorcast/calibration_input.py for exposure and floorcast/calibration.py for chronological selection and intervals. See tests/test_calibration.py for missing minutes, invalid imports and held-out leakage checks. The independent review's three findings were reproduced and fixed. See PROGRESS.md for interview questions and trade-offs.

The weekly candidate won the 15-minute repeating office comparison but failed after the peak moved. Actual coverage dropped to 70.9%. Keep selection offline. No real observation export or coverage log was present. Synthetic study results cannot establish service improvement.

## Next

No numbered roadmap phase remains. Use Sol High to validate an authorized building dataset with seven matching windows, known recording uptime, the correct building revision and timezone. Verify the full row count, run `.venv/bin/python -m scripts.calibrate --observed study.json calls.csv` with private paths and inspect missing blocks, fallback, bias, coverage and error by horizon. Never commit source records. Request Astra Medium review of the resulting evidence before a separate paired parking experiment. Only consider a live selector after that service evaluation. Hosted database network latency and external rollout remain separate tasks.

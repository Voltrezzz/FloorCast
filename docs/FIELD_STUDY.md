# FloorCast field recording guide

The research question is whether historical weekly patterns forecast **new hall calls** accurately at 1, 5 and 15 minutes. Passenger counts, car loads, floor stops and button re-presses can all differ from independent demand. If a controller merges calls while a button stays lit, describe the target as registered calls and document the resulting censoring. Do not claim it measures all arrivals.

## Before recording

1. Obtain authorization for de-identified records and the intended analysis. Use an existing export or supervised observation. Exclude names, badges, device identifiers, images, audio and personal journey histories. Use an arbitrary study code. Keep filled templates, application archives and results in private storage outside the repository.
2. Copy the three files from `docs/field-templates/` or the downloadable kit. Complete `window-plan.md` before examining outcomes. Choose a fixed building revision, same weekday and same local start time for seven consecutive weeks. Choose a duration divisible by 15 minutes. A four-hour window provides 16 non-overlapping 15-minute targets per split. At least nine complete calibration blocks are needed for a finite 90% interval. Shorter pilots can still test the collection process.
3. Confirm synchronized clocks, matching floor numbers and independent evidence that every included floor was monitored. A single observer at a lobby cannot certify a whole building. Avoid windows containing a skipped or repeated local minute. The offset may change between weeks.

## Record two independent files

**hall-calls.csv** uses one row per independently registered call. Give each call a stable, unique, non-personal source_event_id. Record observed_at with an explicit UTC offset, integer origin, and direction (up or down) or destination. Leave unknown count and destination empty. An example of the format is `evt-001,2026-01-05T08:12:15+05:30,0,up,,`. Do not copy the example into a study. Count one call regardless of party size.

**uptime.csv** uses one row per uninterrupted period of verified recording across all studied floors. Enter started_at and ended_at with ISO offsets, for example `2026-01-05T08:00:00+05:30,2026-01-05T12:00:00+05:30`. The end is exclusive. Record separate spans around outages. Use seconds with at most six fractional digits, or minute precision at exact boundaries. Never infer uptime from the first and last calls. Include periods with no calls when monitoring is confirmed.

## Export an archive snapshot

Use the live Python application. The static Pages replay has no private archive. Apply the correct building first. Under **Data archive → Imported datasets** preview the hall calls. Resolve invalid or conflicting records and check duplicates. Each import accepts up to 2,000 data rows and 1 MiB. Use multiple files under the same source and unchanged building revision for up to 10,000 unique calls. Preserve the independent count. Disclose any sampling and do not silently truncate a larger study.

When a dataset has multiple imports, select **Through version** to reproduce the intended snapshot. Version 2 includes batches 1 and 2. Record the selected version with the building revision. Choose **Study ZIP · all rows**. This export respects the version and ignores floor, direction and page filters. Extract privately. Confirm the row count and revision. Keep the normalized calls.csv unchanged. Replace the empty uptime.csv with the recording log. In study.json set only timezone (e.g. Asia/Kolkata), scenario.demand.starts_at (week one local YYYY-MM-DDTHH:MM) and scenario.demand.minutes according to the frozen plan. Leave the seven coverage lists empty when passing uptime.csv. A manually prepared legacy manifest with explicit minute ranges is still supported without the uptime option.

## Check before scoring

Run from the repository root with STUDY pointing to the private extraction directory. The command reads files offline. Use a clean checkout of the same commit throughout. Input limits are 1 MiB each for study, uptime and preflight, and 4 MiB for calls. Choose fresh output paths for each attempt. Shell redirection truncates existing files, even if a command fails.

```bash
.venv/bin/python -m scripts.calibrate --observed "$STUDY/study.json" "$STUDY/calls.csv" \
  --uptime "$STUDY/uptime.csv" --check-only > "$STUDY/check.json"
```

Check the seven observed-minute totals and complete and fallback blocks by horizon. A fallback block lacks at least one of four prior matching blocks. A fully monitored silent minute counts as zero. A partly monitored minute is missing. Overlapping or contiguous recording spans are combined before evaluating each minute. A complete design requires every minute and enough calibration blocks at each horizon. An incomplete design still returns a diagnostic report. An entirely unmatched dataset is rejected. A passing check cannot establish that the source captured every call, that the data are authentic or that the building is representative.

If there are gaps, retain them and disclose departures from the frozen plan. Never move a window to improve held-out scores. Retain the reviewed report separately. After review, score with the following command.

```bash
.venv/bin/python -m scripts.calibrate --observed "$STUDY/study.json" "$STUDY/calls.csv" \
  --uptime "$STUDY/uptime.csv" --require-preflight "$STUDY/check.json" > "$STUDY/scores.json"
```

Check the exit status before using either output. The scoring command recomputes the report before evaluation. Any change to the manifest, calls or uptime bytes, Git revision, dependency lock hashes or coverage diagnostics requires review again. JSON key order and indentation in check.json may differ. Duplicate keys in either JSON input are rejected. If the check fails, investigate changes against the frozen plan and record the reason before creating a new report.

`preflight_verified` means the reports matched. It cannot certify consent, source authenticity, unchanged uncommitted code, independent review or complete monitoring. A matching incomplete design remains incomplete. Keep diagnostic studies separate from confirmatory results. The legacy command without either flag still scores without a comparison.

Store all JSON privately. Inspect missingness, fallback rates, signed bias, MAE, RMSE, interval width and coverage. Separate validation choices from held-out results. Record limitations and obtain independent review before a paired service experiment. This study does not enable a live forecasting change.

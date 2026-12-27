# Event and storage contracts

Only [hall-call v1](../contracts/hall-call.schema.json) is executable today. See [shared fixtures](../contracts/cases.json). Its closed field set rejects controller inputs containing hidden destinations or counts. An ID is an opaque reference. Never encode private information in IDs or derive the public sequence from the number of private events.

## Proposed records

- Internal event key (run_id, seq), with building_id, config_version, version, kind, time_ms, source, recorded_at, optional correlation IDs and a typed payload. Use elapsed integer milliseconds from the run epoch, UTC ingestion time, building timezone for calendar buckets and a strictly increasing per-run sequence for ties. Each filtered stream has its own contiguous cursor. Deduplicate retries using source and source_event_id within a dataset.
- Private arrival carries request_id, origin, destination, party size, category and urgency. A hall call reveals origin and direction only plus envelope identifiers. Validate floor membership and feasible direction against the building. Check ordering and effective time in the engine. JSON shape cannot enforce these.
- Service events link request, car, group and assignment. Emit assignment, departure, landing, door, boarding, exit, cancellation, availability, maintenance, fault and idle/reposition changes. Include actual transferred counts and occupancy privately. Record reason, policy version and visible cost components for decisions. Derive durations from linked timestamps.
- Measurement events include sensor, location, observed time, available time, units, nullable value, confidence and status. Distinguish missing, estimated and measured counts. Retain raw and fused values separately. Track model update cutoff and version.
- Dataset metadata retains source type, import ID, mapping, timezone, validation errors, row lineage and transformations. Keep synthetic, manual, imported and measured sources distinguishable. Preview before transactional import. Preserve prior configuration versions.
- Store building versions, run manifests, events, checkpoints, model parameters and experiment results in one logical database. Index by run and sequence, building/time and car/time. Reference immutable versions. Keep private evaluation data inaccessible to policy queries.

## Recovery target

Commit a batch and its durable cursor together under an expected-version check. A checkpoint references that committed prefix, configuration, clock, outstanding commands, waiting passengers, car states, deadlines, generator states and model versions. Store serializable domain records. Reconstruct scheduled work from explicit deadlines or replay from the original seed and logged external inputs. SimPy generator frames are unsuitable as durable snapshots.

After restart acquire exclusive run ownership, validate versions and replay committed inputs to the cursor with external side effects suppressed. Compare reconstructed state against the recorded digest before accepting commands. Fail closed on gaps or mismatches. Resume paused so host sleep cannot add simulated time. Test failure before and after commit, duplicate submissions, corrupt checkpoints and full replay equivalence before enabling hosted writes.

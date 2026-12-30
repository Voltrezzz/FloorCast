# Synthetic office calls

`calls.csv` is an 84-day call record from Monday 5 January 2026 at 00:00 to Monday 30 March at 00:00, exclusive. All times use a fixed +05:30 offset. Every minute in that interval is considered observed, including minutes with zero calls. This fixture contains simulated records only.

Generate it with Python 3.12 from the repository root after setup.

```sh
.venv/bin/python -m scripts.make_dataset
.venv/bin/python -m scripts.make_dataset --seed 43 --output-dir ../scratch/office-seed-43
```

Seed 42 reproduces the committed CSV byte for byte. Read the full CSV directly for research. Its row count exceeds the dashboard's whole-dataset limit. Each row represents one pickup request, with `event_id,timestamp,origin,destination,direction,passenger_count` in that order. IDs are unique within each seeded dataset. Rows are ordered by local timestamp. Ties use ascending origin, destination and party size before IDs are assigned. Floor numbers are integers. Party size is drawn independently from 1, 2, 3 and 4 with probabilities 78%, 16%, 5% and 1%.

## Building and traffic assumptions

`office.json` is a FloorCast scenario with L0 as the lobby, 24 nominal occupants on each of nine workspace floors, two eight-place cars starting at L0 and L5, and collective service. Both cars can serve all floors. Travel is 2 s per floor. Opening, dwell and closing take 1 s each. The scenario is a one-day hybrid configuration with zero automatic demand. A CSV evaluation runner can supply requests to it using offsets from the local day boundary. The generator produces exogenous requests and does not inspect the cars or change arrivals with policy or occupancy.

Independent Poisson streams overlap. The table gives starts, lengths and rates before day-to-day scaling.

| Stream | Start | Duration | Calls/min | Trips |
|---|---|---:|---:|---|
| Background | 00:00 | 24 h | 0.05 on working days, 0.012 otherwise | Uniform origins and distinct destinations |
| Morning | 08:30 with jitter | 60 min | 1.8 | L0 to a uniform workspace floor |
| Lunch departures | 12:00 with jitter | 35 min | 1.4 | Uniform workspace floor to L0 |
| Lunch returns | 13:00 with jitter | 40 min | 1.2 | L0 to a uniform workspace floor |
| L5 exit rush | 18:00 with jitter, 17:00 in week 12 | 20 min | 2.2 | L5 to L0 |
| Other exits | 17:30 | 60 min | 0.7 | Uniform workspace floor excluding L5 to L0 |
| Event arrivals | 15:00 on event days | 25 min | 1.8 | L0 to L8 |
| Event departures | 16:00 on event days | 25 min | 1.8 | L8 to L0 |

Morning, lunch and regular exit rates share a daily uniform multiplier from 0.85 to 1.15. Each jittered stream starts independently up to ten whole minutes early or late. Arrival times are truncated to whole seconds. Weekends and the assumed office holidays of January 26, March 4 and March 19 have background traffic only. Event days are January 22, February 19 and March 17. The fixture models call requests and party size without tracking individuals or requiring morning and evening passenger totals to balance.

## Chronological protocol

Each boundary is local midnight. Start is inclusive and end is exclusive.

| Split | Weeks | Interval | Seed 42 calls | Passengers |
|---|---|---|---:|---:|
| Train | 1–8 | January 5 to March 2 | 14,412 | 18,525 |
| Validation | 9–10 | March 2 to March 16 | 3,384 | 4,391 |
| Normal test | 11 | March 16 to March 23 | 1,575 | 2,012 |
| Shifted test | 12 | March 23 to March 30 | 1,777 | 2,311 |
| Both test weeks | 11–12 | March 16 to March 30 | 3,352 | 4,323 |

Phase 3 should use observed timestamps and origins with calendar features known at prediction time. The assumed holiday dates are calendar inputs. Event schedules, realized jitter, daily rates, and the injected rush change belong to the simulation design. Keep them out of model features. Fit on the training interval and select settings on validation. Score weeks 11 and 12 separately. When building features or targets, maintain the time boundary even if a prediction spans more than one five-minute bin.

When replaying separate calendar days, set `demand.starts_at` to that day's local midnight and carry forward the appropriate model history. The base scenario uses the existing default forecast version. The normal test week includes an event and a holiday. The shifted test week has neither. Their comparison measures generalization across these realized weeks. To isolate the effect of moving the rush, a later experiment would need matched traffic conditions with and without that change.

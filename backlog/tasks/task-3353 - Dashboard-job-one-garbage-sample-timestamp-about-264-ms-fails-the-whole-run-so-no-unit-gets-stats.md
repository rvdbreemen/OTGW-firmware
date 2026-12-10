---
id: TASK-3353
title: >-
  Dashboard job: one garbage sample timestamp (about 2^64 ms) fails the whole
  run, so no unit gets stats
status: Done
assignee: []
created_date: '2026-12-10T06:21:49Z'
updated_date: '2026-12-10T21:00:55Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1258000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Live v0.8.3 job fails since 2026-12-09 23:06Z with ValueError: year 584556076 is out of range (stats.utc_hour via roll_add in run_hot, stats.utc_day via split_by_day in _build). One sample with a garbage timestamp aborts the whole run for every unit, so overview, map and gaps_30d went stale (about 8 h at 07:20 CET). Fix: skip and count samples outside a plausible window, show the count in the aggregate so a bad unit stays visible. Also find which unit and field carries the value (firmware task if a unit really sends it). Found 2026-12-10 07:20 during the 0.9.0 pre-deploy check, before any deploy.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A sample with a timestamp outside the plausible window no longer fails the run: red test first on 6d7f866 (ValueError), then green
- [x] #2 The skipped count per unit is stored in the aggregate and shown, so a bad unit is visible, not hidden
- [x] #3 Mutants for the window check and the count are red; full suite and rehearsal green
- [x] #4 Source of the garbage value named (unit id first 4 chars, field) and handed to the firmware side
- [x] #5 Local commit only; deploy with the 0.9.0 image after load is below 4
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Find the source read-only (unit id first 4 chars, field). 2. Red test with a synthetic 2^64 ms sample. 3. Guard in iter_samples and split_by_day, count in the aggregate. 4. Suite, mutants, rehearsal in lane/combined, new tarball.
<!-- SECTION:PLAN:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Fixed and live. A sample time that is not a time no longer stops the job: decode_record subtracts 2^64 from a time of 2^63 or more (exact), drops and counts every item still outside 1970..2100, and a record whose own t0 is not a time gives an error. Evidence per AC (OTGW-dashboard repo; recorded numbers, NOT re-run in this session):
#1 tests/test_garbage_sample_time.py, 15 tests, red on the app of 6d7f866 (failures=11, errors=4: ValueError and times like 18446745870566746616), green after. docs/HANDOFF.md section 28.
#2 stored per unit in the aggregate (skipped_t_30d) and shown in GET /api/units. API ONLY: no page shows it (grep of frontend/ for skipped_t: 0 hits); a follow-up task for a unit page badge is planned. Live: key present on 7 of 7 units, sum 0. docs/api.md 'Sample times'.
#3 15 time-* mutants, all RED; full suite 288 tests OK, 0 skipped; rehearsal 'REHEARSAL OK: every expectation of the plan held', exit 0. docs/DEPLOY-0.9.0.md section 8.
#4 source named: unit qtoe (first 4 characters), one SAT tick, record created 2026-12-09 23:05:12Z, firmware RemoteTelemetryCodec.h:281 satEncode writes (uint64_t)(t - prevT) (HANDOFF 28); handed to the firmware side as TASK-3359.
#5 held at build time (local commit only), then deployed with the 0.9.0 image on 2026-12-10 (the load gate was relaxed for the image step by the coordinator, DEPLOY-0.9.0 section 10; load 6.5 to 8.0 at that moment). First catch-up run ok, skipped_t_30d 0 for all units.
Not verified: HANDOFF 28 'Not verified' (that the firmware sends these only as a 1 ms step back; real traffic at fleet scale).
<!-- SECTION:FINAL_SUMMARY:END -->

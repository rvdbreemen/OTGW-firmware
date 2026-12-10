---
id: TASK-3353
title: >-
  Dashboard job: one garbage sample timestamp (about 2^64 ms) fails the whole
  run, so no unit gets stats
status: In Progress
assignee: []
created_date: '2026-12-10T06:21:49Z'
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
- [ ] #1 A sample with a timestamp outside the plausible window no longer fails the run: red test first on 6d7f866 (ValueError), then green
- [ ] #2 The skipped count per unit is stored in the aggregate and shown, so a bad unit is visible, not hidden
- [ ] #3 Mutants for the window check and the count are red; full suite and rehearsal green
- [ ] #4 Source of the garbage value named (unit id first 4 chars, field) and handed to the firmware side
- [ ] #5 Local commit only; deploy with the 0.9.0 image after load is below 4
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Find the source read-only (unit id first 4 chars, field). 2. Red test with a synthetic 2^64 ms sample. 3. Guard in iter_samples and split_by_day, count in the aggregate. 4. Suite, mutants, rehearsal in lane/combined, new tarball.
<!-- SECTION:PLAN:END -->

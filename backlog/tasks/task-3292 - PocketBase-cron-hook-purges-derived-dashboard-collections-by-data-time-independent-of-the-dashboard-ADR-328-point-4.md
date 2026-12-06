---
id: TASK-3292
title: >-
  PocketBase cron hook purges derived dashboard collections by data time,
  independent of the dashboard (ADR-328 point 4)
status: To Do
assignee: []
created_date: '2026-12-06T18:45:00Z'
updated_date: '2026-12-06T20:05:00Z'
labels:
  - remote-telemetry
  - privacy
  - dashboard
milestone: 2.0.0
dependencies: []
ordinal: 1267000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-328 (Proposed) point 4, ADR-302 decision 4 'verified on the server'. Today only retention.pb.js:5-10 purges, and only batches; dash_* purges run in the dashboard job (jobs.py:217-222) and stop when the container stops. Add a PocketBase cron hook beside retention.pb.js: dash_hot after 26 h, dash_series, dash_decode_cache, dash_unit_stats after 30 days, by the time of the data, not the row creation. dash_audit and dash_state_events stay unpurged (Robert, 2026-12-06: 'C: laten zoals nu'). Implementation waits for Robert's acceptance of ADR-328.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Server test with the dashboard stopped: rows older than their limit are gone after the hook runs; a mutant that purges only batches fails it
- [ ] #2 Purge uses the data time (hour, start, day), shown by a backfilled row created now with an old data time being removed
- [ ] #3 Deployed to the collection point; docker logs show the cron line
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
72 h hot window asked 2026-12-06 21:0x, Robert chose raw pages + v0.8.0 export route; hot store stays 24 h/26 h; if a 72 h hot window is wanted later it needs a small ADR amending ADR-328 point 4 (about 74 h), see architect analysis 2026-12-06. (Recorded by Agent: Claude (otgw-architect) on the coordinator's relay of 21:03.)
<!-- SECTION:NOTES:END -->

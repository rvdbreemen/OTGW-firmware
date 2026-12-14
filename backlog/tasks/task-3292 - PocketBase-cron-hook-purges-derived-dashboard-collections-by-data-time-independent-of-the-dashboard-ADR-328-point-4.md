---
id: TASK-3292
title: >-
  PocketBase cron hook purges derived dashboard collections by data time,
  independent of the dashboard (ADR-328 point 4)
status: Done
assignee: []
created_date: '2026-12-06T18:45:00Z'
updated_date: '2026-12-14T21:01:12Z'
labels:
  - remote-telemetry
  - privacy
  - dashboard
milestone: 2.0.0
dependencies: []
priority: high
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
- [ ] #4 The hook change is deployed only after Robert's word and with a PocketBase restart done in a quiet slot that is outside the TASK-3354 measurement windows, with backup, rollback and guard fields read before and after
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
72 h hot window asked 2026-12-06 21:0x, Robert chose raw pages + v0.8.0 export route; hot store stays 24 h/26 h; if a 72 h hot window is wanted later it needs a small ADR amending ADR-328 point 4 (about 74 h), see architect analysis 2026-12-06. (Recorded by Agent: Claude (otgw-architect) on the coordinator's relay of 21:03.)

2026-12-11 otgw-docs, coverage report of ADR-328 (Accepted) by dashboard-builder, read-only, relayed by the coordinator; the file and line citations are his, not re-opened by otgw-docs. Result: points 1 and 4 are not implemented. POINT 4 (this task): the only cronAdd in the 5 live PocketBase hook files is retention.pb.js:5, and it deletes only batches (:8). Every expiry of a derived row is done by the dashboard container inside its job: jobs.py:378-379 (dash_series 30 days by data hour; dash_hot 26 h), :240-241 (dash_decode_cache and dash_unit_stats by created time, not data time), :243 (dash_aggregates 2 days). If the dashboard container stops, only batches expire. Exposure: no row can exceed 30 days before 2027-01-03 (first data 2026-12-04), so the 30-day promise is not broken yet. RESTART: a hook change needs a PocketBase restart. A restart inside the TASK-3354 measurement resets window 1 again and fails the hot passes while it runs. Window 1 is the first 100 job runs after the deploy instant 2026-12-11T10:04:21Z; window 2 is the next 100 (the coordinator's order says to give the exact length: at the baseline cadence of about 100 runs in 24 h that is about 24 h per window, an estimate, not measured). So 'after window 1' still falls inside window 2; a quiet slot clear of both windows comes after window 2. dashboard-builder builds the hook change in the repo and does not deploy; deploy only after Robert's word, with backup, rollback and the guard read.

2026-12-11 otgw-docs, relayed from dashboard-builder via the coordinator, lane lane/adr-328, uncommitted and not deployed: the PocketBase cron otgwDerivedRetention runs hourly at minute 37 and purges by data time: dash_hot 26 h, dash_aggregates 2 days, dash_series, dash_unit_stats, dash_decode_cache, dash_job_runs and dash_guard_events 30 days. It runs inside PocketBase, so it works with or without the dashboard container. Same test base as TASK-3291 (real PocketBase 0.40.6: 6 FAIL on the old hooks, 8 OK on the new, 29 mutants red). Deploy only on Robert's word and after TASK-3354 window 2. Nothing ticked.

2026-12-11 otgw-docs, relayed from dashboard-builder via the coordinator (not re-run by otgw-docs). Commit 3959216 on lane/adr-328 of the private dashboard repo (details and the numbers in the TASK-3291 note): the new file otgw_dash_retention.pb.js registers the cron otgwDerivedRetention, hourly at minute 37, with one log line per run (for AC3: the docker logs should show that line after a deploy); the purge uses the data time of the row (AC2), through purgeDerived in otgw_dash_lib.js. Tests: 10 new tests, red on the old hooks (7 FAIL and 1 ERROR), green on the new; 31 new PocketBase mutants red, plus 2 app mutants that keep the PocketBase purge from ever being more eager than the dashboard job. NOT verified: the cron firing at minute 37 on the NAS; no deploy was done and PocketBase was not restarted. Nothing ticked.

2026-12-11 otgw-docs, on the coordinator's order, wording relayed by dashboard-builder. Robert answered question 12 of 23 (when PocketBase restarts for the ADR-328 hooks) and question 13 of 23 (what delete does with dash_aggregates) interactive 14:25 (the time the answer batch of questions 10 to 17 reached the coordinator; the harness gives no per-answer minute), by picking 'A: na venster 2' and 'A: zoals gebouwd'. (a) The cron hook is deployed only after a full window 2 of TASK-3354, in a quiet hour, with backup, rollback and the guard fields read before and after; estimate only (dashboard-builder): window 2 is full about 2026-12-13 12:30Z. AC4 of this task stays open: his word on the timing is given, the deploy is not done. (b) The cron expires aggregates after 2 days, independent of the dashboard; delete-day and delete-all leave dash_aggregates untouched (TASK-3291). Robert accepts the departure from ADR-328 point 1; the architect writes the amending ADR. State per dashboard-builder (not re-run by otgw-docs): built and tested, NOT deployed. Nothing ticked.
<!-- SECTION:NOTES:END -->

## Closure

Closed 2026-12-14: landed and live since 0.10.0. `otgw_dash_retention.pb.js` runs `cronAdd("otgwDerivedRetention", "37 * * * *")`.

---
id: TASK-3291
title: >-
  Dashboard delete hooks: derived rows deleted in the same transaction as the
  batches (ADR-328 point 1)
status: To Do
assignee: []
created_date: '2026-12-06T18:42:00Z'
updated_date: '2026-12-11T13:43:02Z'
labels:
  - remote-telemetry
  - privacy
  - dashboard
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1266000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-328 (Proposed) point 1. delete-day (otgw_dash_routes.pb.js:60-76) and delete-all (:78-90) in the OTGW-dashboard repository delete only from batches inside the hook transaction; the derived rows (dash_hot, dash_series, dash_decode_cache, dash_unit_stats; dash_aggregates emptied) go through the dashboard service in a separate call. Move them into the hook transaction. Implementation waits for Robert's acceptance of ADR-328.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After delete-day, no dash_hot, dash_series or dash_decode_cache row of that telemetry ID in the range remains; after delete-all, no derived row of that ID remains (route test)
- [ ] #2 An error injected after the batch delete rolls back batches and derived rows together; a mutant that deletes derived rows outside the transaction fails the test
- [ ] #3 Deployed to the collection point with a pb_data copy that is deleted within 7 days (ADR-328 point 2)
- [ ] #4 The hook change is deployed only after Robert's word and with a PocketBase restart done in a quiet slot that is outside the TASK-3354 measurement windows, with backup, rollback and guard fields read before and after
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, coverage report of ADR-328 (Accepted) by dashboard-builder, read-only, relayed by the coordinator; the file and line citations are his, not re-opened by otgw-docs. Result: points 1 and 4 are not implemented. POINT 1 (this task): deregister is covered in one transaction (otgw_dash_routes.pb.js:122-128, tombstone :157-164). Delete-day (:75) and delete-all (:90) delete only batches inside the hook; the derived rows follow in a separate dashboard call (service.py:446-453 _forget_decoded), so it is not atomic. dash_unit_stats and dash_aggregates are only rebuilt by the next run, so old rows can stay up to 2 days after a delete-all (AC1 as written, 'no derived row of that ID remains', does not hold for those two on the current code). The hook change needs a PocketBase restart: same rule as TASK-3292, outside the TASK-3354 measurement windows, after Robert's word, with backup, rollback and guard read; no deploy by dashboard-builder.

2026-12-11 otgw-docs, relayed from dashboard-builder via the coordinator, lane lane/adr-328, uncommitted and NOT deployed. As built: delete-day and delete-all remove, in ONE transaction, the batches, the unit's dash_decode_cache, dash_series, dash_hot, the wm: and rl: watermarks and dash_unit_stats (delete-day only the rows of the UTC hours of the removed batches), plus the audit row. dash_aggregates is NOT touched by them (deregister still empties it); the new PocketBase cron otgwDerivedRetention expires every aggregate older than 2 days with or without the dashboard. Tests against a real PocketBase 0.40.6: 6 FAIL on the old hooks, 8 OK on the new, 29 mutants red; still to do: full suite, final mutant run, docs. Why dash_aggregates is left alone: with the existing dashboard tests, two tests in tests/test_app.py failed on the first version of lane/adr-328, which emptied dash_aggregates on every delete-day or delete-all of any unit. The landing page and every unit page are served from the newest aggregate row, so they went blank until the next job run ended (minutes, up to 30 or more in a bad case). An earlier statement of dashboard-builder that the visible result stays the same was wrong for this part; he corrected it himself. The names of the two failing tests were not in the message otgw-docs received. Departure from the text of ADR-328 point 1, which names dash_aggregates: stated here and to be stated in the commit and in this task's final summary. Consequence of the as-built choice: the old fleet blob (sums over all units, including the deleted unit's numbers) stays visible for up to one job run, at most 2 days if the dashboard is stopped; the 7-day promise holds with a large margin. The alternative (empty the aggregates in the same transaction plus a dashboard release with a sensible empty state, today it shows 404 or stale) is an open decision for Robert, see the decisions list item on the PocketBase restart. Deploy only on Robert's word and after TASK-3354 window 2. Nothing ticked.

2026-12-11 otgw-docs, relayed from dashboard-builder via the coordinator (not re-run by otgw-docs); supersedes the numbers of my earlier note. The ADR-328 hook work is committed as 3959216 on lane/adr-328 of the private dashboard repo (based on 5800fae; 7 files, +398/-11: pb_hooks otgw_dash_lib.js with forgetDerived and purgeDerived, otgw_dash_routes.pb.js, the NEW otgw_dash_retention.pb.js, docs/api.md, docs/HANDOFF.md section 36, tests/test_pb_derived_retention.py, tests/run_mutants.py). Push of that branch to the private repo was approved; NO deploy, NO PocketBase restart. Evidence for AC1 and AC2: the new module has 10 tests, red on the old hooks (7 FAIL and 1 ERROR; the other 2 go red only under their mutants), green on the new hooks; 31 new PocketBase mutants are all red, plus 2 app mutants (parity: the PocketBase purge is never more eager than the dashboard job); the 35 older mutants are red after two stale ones were repaired (state-hook-ignores-admin-edits and state-hook-records-every-save, stale since the TASK-3213 reformat) and one equivalent one was retired (hot-delete-keeps-the-chunks). Full suite: non-frontend 295 OK, frontend 75 OK; the parity test was added after that run started, a rerun of the non-frontend half follows. Two tests in tests/test_app.py class HttpTests failed on the first version of the hook and were fixed: test_overview_units_unit_and_stats_shapes (the overview showed 'stale' as True) and a test whose name starts test_decoding_leaves_no_scratch_files (the name was shortened in the relay; a GET of /api/units/<other unit> answered 404). Departure from ADR-328 point 1, waiting for Robert's D20b: delete-day and delete-all do NOT empty dash_aggregates (deregister still does); it is in the commit message and in HANDOFF section 36. NOT verified: a real NAS deploy, the cron firing, PocketBase re-executing in place on a write into pb_hooks (such a write restarts PocketBase and resets the TASK-3354 window 1). Nothing ticked: AC3 and AC4 wait for the deploy and Robert's word.

2026-12-11 otgw-docs, on the coordinator's order, wording relayed by dashboard-builder. Robert answered question 12 of 23 (when PocketBase restarts for the ADR-328 hooks) and question 13 of 23 (what delete does with dash_aggregates) interactive 14:25 (the time the answer batch of questions 10 to 17 reached the coordinator; the harness gives no per-answer minute), by picking 'A: na venster 2' and 'A: zoals gebouwd'. (a) The hook change is deployed only after a full window 2 of TASK-3354, in a quiet hour, with backup, rollback and the guard fields read before and after; estimate only (dashboard-builder): window 2 is full about 2026-12-13 12:30Z. AC4 of this task stays open: his word on the timing is given, the deploy is not done. (b) delete-day and delete-all leave dash_aggregates untouched (deregister still empties it); the PocketBase cron expires aggregates after 2 days. Robert accepts the departure from ADR-328 point 1. The architect decides how the ADR records it (an amending ADR is being written); the AC wording of this task follows when the architect asks, with his answer A quoted. No strict variant and no extra dashboard release. State per dashboard-builder (not re-run by otgw-docs): built and tested (non-frontend 300 OK, frontend 75 OK, 314 of 314 mutants red on 4fb5405), NOT deployed. Nothing ticked.
<!-- SECTION:NOTES:END -->

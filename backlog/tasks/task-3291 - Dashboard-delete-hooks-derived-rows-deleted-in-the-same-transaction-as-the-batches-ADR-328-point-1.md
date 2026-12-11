---
id: TASK-3291
title: >-
  Dashboard delete hooks: derived rows deleted in the same transaction as the
  batches (ADR-328 point 1)
status: To Do
assignee: []
created_date: '2026-12-06T18:42:00Z'
updated_date: '2026-12-11T10:34:36Z'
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
<!-- SECTION:NOTES:END -->

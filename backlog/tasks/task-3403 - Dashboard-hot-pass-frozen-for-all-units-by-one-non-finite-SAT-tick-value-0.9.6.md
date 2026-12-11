---
id: TASK-3403
title: >-
  Dashboard: hot pass frozen for all units by one non-finite SAT tick value
  (0.9.6)
status: To Do
assignee: []
created_date: '2026-12-11T08:43:28Z'
updated_date: '2026-12-11T09:28:32Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1337000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
2026-12-11, source: dashboard-builder (relayed by the coordinator; otgw-docs did not check the dashboard). Since about 08:25Z on 2026-12-11 (dashboard 0.9.4, before the 0.9.5 recreate) every hot pass of the dashboard failed with a PocketBase 400. Cause as reported: one unit's SAT tick held a value that is not a number, which Python wrote as NaN into the JSON of the commit. All seven units are committed together in one request, so one bad value stopped the commit for every unit: the device-page charts of every unit stood still. Counts, cards, the job aggregate and the disk guard were not affected. The defect is the dashboard's own, present since 0.9.0, and of the same class as the earlier inf weather value (dashboard docs/HANDOFF.md section 27: round(float('inf') * 10) raised OverflowError and failed a whole run). The fix is planned as dashboard 0.9.6. Open work: reproduce, fix, guard the commit boundary per unit, deploy under the standing gate, fold the backlog, put the gap on record, and file the missing alert as a follow-up.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test is red on dashboard 0.9.5 and green on the fix: seven units, one of them with one bad SAT tick value (nan, inf); red shows the failed commit (PocketBase 400), green shows all seven units committed
- [ ] #2 A boundary guard: one unit's bad value cannot stop the commit of the other units; the task notes list every float( site on device-supplied text that was checked, with file and line and the verdict per site
- [ ] #3 Dashboard 0.9.6 is deployed under the standing gate with the guard fields equal before and after, PocketBase untouched (StartedAt and restarts equal), the recreate instants and the live check recorded
- [ ] #4 Backlog fold done: all seven watermarks current, failing-pass counter 0 for at least ten passes in a row, with the counter readings and instants recorded
- [ ] #5 The gap is on record: from the first failing pass until the fold ended, the affected units (4-character names) and the minutes without chart data per unit
- [ ] #6 A follow-up task is filed for "no alert while the hot pass fails" (watermark age or consecutive failures in the health read), and its id is named here
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, source: dashboard-builder (his message, not checked by otgw-docs). Facts for the gap record and the cause: the hot pass (chart data store) failed on every pass from about 08:25Z until 09:15:54Z on 2026-12-11 and healed at 09:15:53.975Z; nothing was lost except the 8 nan values. Cause as reported: one unit sent a SAT tick with room=nan; stats.parse_tick accepted it; the commit JSON held NaN; PocketBase answered a generic 400; that one unit froze the chart data of all 7 units. Fix in dashboard 0.9.6 on three layers: the decoder drops non-finite numbers, jobs scrub every commit per unit, the client refuses NaN JSON; plus /api/jobs hot.fail_streak. Dashboard 0.9.6 (image ac9b98b) was recreated 09:13:55Z to 09:14:57Z, container StartedAt 09:14:55Z, after 0.9.5 (08:34:49Z to 09:13:55Z). Commit ac9b98b is on lane/task-3354 in the dashboard repo, local, not pushed (his statement). Not yet recorded here, so every AC stays open: the red-on-0.9.5 and green test run (AC1), the list of float( sites checked (AC2), the guard fields before and after and PocketBase untouched (AC3), the seven watermarks and the failing-pass counter over ten passes (AC4), the per-unit minutes without chart data inside the window above (AC5), the follow-up for the missing alert (AC6; hot.fail_streak is a counter in /api/jobs, not an alert). Nothing ticked.

2026-12-11 otgw-docs, coordinator's statements relayed: no AC of this task is ticked yet. The 10-pass proof and the final report come from dashboard-builder at about 10:32 local; the coordinator then sends the evidence per AC and the Final Summary is filled from it. The evidence announced so far (all dashboard-builder's numbers, none of it checked by otgw-docs): tests red 9 on 0.9.5 and green 10, 15 mutants red, full suite 281 + 75, source tarball built twice identical, backup and rollback line, guard fields equal before and after, PocketBase untouched, gap 52 minutes x 7 units, 313 of 350 unit-minutes with a sample. Follow-up approved by the coordinator for AC6: a visible degraded signal when a hot pass fails 3 passes in a row, no change to the guard. The task for it is not filed yet; AC6 needs its id.

2026-12-11 otgw-docs: AC6 follow-up filed as TASK-3404 (visible degraded signal after 3 failed hot passes in a row, signal only, guard and commit logic unchanged; milestone 2.0.0, priority medium, label dashboard; approved by the coordinator). AC6 stays unticked until TASK-3404 is built and deployed. Nothing else ticked.
<!-- SECTION:NOTES:END -->

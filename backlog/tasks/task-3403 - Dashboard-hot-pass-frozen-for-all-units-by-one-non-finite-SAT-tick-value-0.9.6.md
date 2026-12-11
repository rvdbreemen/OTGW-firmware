---
id: TASK-3403
title: >-
  Dashboard: hot pass frozen for all units by one non-finite SAT tick value
  (0.9.6)
status: To Do
assignee: []
created_date: '2026-12-11T08:43:28Z'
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

---
id: TASK-3408
title: >-
  Dashboard service: serve an empty state instead of 404 on every unit page
  while no dash_aggregates row exists
status: To Do
assignee: []
created_date: '2026-12-11T11:01:02Z'
labels:
  - dashboard
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1342000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by dashboard-builder on 2026-12-11: while no dash_aggregates row exists (as after a deregister today), every unit page of the dashboard answers 404. It should serve a sensible empty state instead. Follow-up of ADR-328 point 1 (TASK-3291). Not for deploy before Robert's decision D20b on what a delete does to dash_aggregates is recorded in the task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test: with no dash_aggregates row for a unit, its unit page answers 200 with an empty state and no chart data (no 404); the test is red on the current code and green on the fix, both runs quoted
- [ ] #2 The empty state text says in plain words that no data has been collected yet, without a unit id, address or other private value
- [ ] #3 Not deployed before Robert's D20b answer is recorded in this task in his own words with the DM id
<!-- AC:END -->

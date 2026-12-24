---
id: TASK-3818
title: 'OTGW32: find the cause of the short dips of the free memory'
status: To Do
assignee: []
created_date: '2026-12-24T11:55:06Z'
labels:
  - memory
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3774000
workflow_history:
  - at: '2026-12-24T11:55:07Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
At rest without a page beta.835 on .76 dipped from 96944 B to 79004 B free within a second (start 3, 12:35:29); the lowest value counter then said 33096 B, which may be a sum of different moments. Beta.823 had 908 B left in one dip. Cause unknown. Plan: OTGW-field-data/_comms/plan_heap_dip_cause_2026-12-24.md.

Robert, interactive in the coordinator session, 12:52 on 2026-12-24: "Ja, in 2.0.0 (Recommended)". Measure first, decide on a repair afterwards.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Packets per second and free memory are measured next to each other on .76, with a network capture, and the dips are matched with what happened in that second
- [ ] #2 The cause is named with evidence, or the notes say which causes are ruled out and what is still open
- [ ] #3 The result with a proposal (repair, or accept with the reason) is put to Robert before any code changes
<!-- AC:END -->

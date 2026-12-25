---
id: TASK-3776
title: 'OT-Direct: HW=A is lost at a restart'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T18:18:59Z'
updated_date: '2026-12-25T10:32:49Z'
field_updated_at:
  status: '2026-12-24T01:28:41.002Z'
  assignee: '2026-12-24T01:28:41.002Z'
  content: '2026-12-25T10:32:49.400Z'
labels:
  - firmware
  - ot-direct
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3735000
workflow_history:
  - at: '2026-12-23T18:21:30Z'
    status: To Do
  - at: '2026-12-24T01:28:41Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, vier in 2.0.0 (Recommended)". Found by reading origin/dev deb2301e3, not reproduced yet. See OTDirect.ino:4573. HW=0 and HW=1 survive a restart (TASK-1836), HW=A does not. First confirm what the PIC does with HW=A at a restart.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The PIC behaviour of HW=A at a restart is cited from the PIC source, and the OTGW32 does the same or the difference is explained
- [ ] #2 A host test is red on the old code and green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 11:30, otgw-dev-2: Rebased on dev b9da4d2f2 (beta.883), local on lane/otd-land-3773-3776, not on dev, not built and not run on a gateway: TASK-3773 023018c82 (beta.896), TASK-3774 34e799b94 (beta.897), TASK-3775 ab0f59674 (beta.898), TASK-3776 05d0aac49 (beta.899). Approved by otgw-architect by reading, 2026-12-25 10:05. Host tests on 05d0aac49: 210 files, 209 green, 1 red: tests/test_sat_min_start_setpoint_3269.py, 2 of its 41 tests. The same two are red on dev; that test is behind the firmware (notes of TASK-3269, 11:29). Evidence: OTGW-field-data/_evidence/task-3775-3776/wide/result_05d0aac49.txt.
<!-- SECTION:NOTES:END -->

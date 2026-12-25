---
id: TASK-3775
title: >-
  OT-Direct: a mode switch by the user drops the stored HW=, SW=, SH= and UI=
  until the next boot
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T18:15:47Z'
updated_date: '2026-12-25T10:32:47Z'
field_updated_at:
  status: '2026-12-24T01:28:39.737Z'
  assignee: '2026-12-24T01:28:39.737Z'
  content: '2026-12-25T10:32:47.853Z'
labels:
  - firmware
  - ot-direct
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3734000
workflow_history:
  - at: '2026-12-23T18:18:57Z'
    status: To Do
  - at: '2026-12-24T01:28:39Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, vier in 2.0.0 (Recommended)". Found by reading origin/dev deb2301e3, not reproduced yet. When the user changes the OT-Direct mode, the stored overrides are cleared from the running state and come back only at the next boot. TASK-1944 solved the same for the automatic switch at boot only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a mode switch by the user the stored HW=, SW=, SH= and UI= values are in force without a restart
- [ ] #2 A host test is red on the old code and green on the fix
- [ ] #3 Bench check on an OTGW32, or the field proof rule
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 11:30, otgw-dev-2: Rebased on dev b9da4d2f2 (beta.883), local on lane/otd-land-3773-3776, not on dev, not built and not run on a gateway: TASK-3773 023018c82 (beta.896), TASK-3774 34e799b94 (beta.897), TASK-3775 ab0f59674 (beta.898), TASK-3776 05d0aac49 (beta.899). Approved by otgw-architect by reading, 2026-12-25 10:05. Host tests on 05d0aac49: 210 files, 209 green, 1 red: tests/test_sat_min_start_setpoint_3269.py, 2 of its 41 tests. The same two are red on dev; that test is behind the firmware (notes of TASK-3269, 11:29). Evidence: OTGW-field-data/_evidence/task-3775-3776/wide/result_05d0aac49.txt.
<!-- SECTION:NOTES:END -->

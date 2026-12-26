---
id: TASK-3775
title: >-
  OT-Direct: a mode switch by the user drops the stored HW=, SW=, SH= and UI=
  until the next boot
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-23T18:15:47Z'
updated_date: '2026-12-26T00:39:33Z'
field_updated_at:
  status: '2026-12-26T00:39:33.833Z'
  assignee: '2026-12-24T01:28:39.737Z'
  content: '2026-12-26T00:39:33.833Z'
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
  - at: '2026-12-26T00:39:33Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, vier in 2.0.0 (Recommended)". Found by reading origin/dev deb2301e3, not reproduced yet. When the user changes the OT-Direct mode, the stored overrides are cleared from the running state and come back only at the next boot. TASK-1944 solved the same for the automatic switch at boot only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a mode switch by the user the stored HW=, SW=, SH= and UI= values are in force without a restart
- [x] #2 A host test is red on the old code and green on the fix
- [ ] #3 Bench check on an OTGW32, or the field proof rule
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 11:30, otgw-dev-2: Rebased on dev b9da4d2f2 (beta.883), local on lane/otd-land-3773-3776, not on dev, not built and not run on a gateway: TASK-3773 023018c82 (beta.896), TASK-3774 34e799b94 (beta.897), TASK-3775 ab0f59674 (beta.898), TASK-3776 05d0aac49 (beta.899). Approved by otgw-architect by reading, 2026-12-25 10:05. Host tests on 05d0aac49: 210 files, 209 green, 1 red: tests/test_sat_min_start_setpoint_3269.py, 2 of its 41 tests. The same two are red on dev; that test is behind the firmware (notes of TASK-3269, 11:29). Evidence: OTGW-field-data/_evidence/task-3775-3776/wide/result_05d0aac49.txt.

2026-12-26 otgw-docs, evidence opened and read. On dev in a87d60635. #1 and #2: tests/test_otd_stored_commands_3775.py, old code red (8 of 13 tests, run of 06:34 on 2026-12-25), new code green, and seven wrong variants red; test_sat_disable_handback.py green. Run again on dev ecde73f20: green (OTGW-field-data/_evidence/docs-landing-ecde73f20/). Evidence: OTGW-field-data/_evidence/task-3775-3776/result.txt.

#3 stays open. Bench on an OTGW32, beta.923, in loopback (simulated answers): after GW=S and GW=L the stored hot-water setpoint went out 3 times (MsgID 57 with 60) and the hot-water bit was on in 39 of 39 MsgID 0. SW= and HW= only; SH= and UI= were not looked at on the unit. Evidence: OTGW-field-data/_builds/2.0.0-beta.923+6454054.md, line of 00:46.
<!-- SECTION:NOTES:END -->

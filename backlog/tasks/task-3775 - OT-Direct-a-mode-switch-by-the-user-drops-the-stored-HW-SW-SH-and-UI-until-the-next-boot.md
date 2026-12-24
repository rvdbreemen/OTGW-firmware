---
id: TASK-3775
title: >-
  OT-Direct: a mode switch by the user drops the stored HW=, SW=, SH= and UI=
  until the next boot
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T18:15:47Z'
updated_date: '2026-12-24T01:28:39Z'
field_updated_at:
  status: '2026-12-24T01:28:39.737Z'
  assignee: '2026-12-24T01:28:39.737Z'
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

---
id: TASK-3776
title: 'OT-Direct: HW=A is lost at a restart'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T18:18:59Z'
updated_date: '2026-12-24T01:28:41Z'
field_updated_at:
  status: '2026-12-24T01:28:41.002Z'
  assignee: '2026-12-24T01:28:41.002Z'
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

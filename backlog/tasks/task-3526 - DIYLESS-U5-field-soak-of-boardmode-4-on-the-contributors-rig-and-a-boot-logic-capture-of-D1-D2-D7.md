---
id: TASK-3526
title: >-
  DIYLESS U5: field soak of boardmode 4 on the contributor's rig and a boot
  logic capture of D1/D2/D7
status: To Do
assignee: []
created_date: '2026-12-17T21:53:49Z'
updated_date: '2026-12-17T23:22:28Z'
labels:
  - combo
  - hardware
dependencies:
  - TASK-3524
priority: medium
ordinal: 1449000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-354 Verification: 24 h soak without OT bus loss, pixel works, logic capture of the first 2 s of boot on D1/D2/D7 to judge Decision 7 (NVS needed or not). Evidence from Crash-Evans; build ledger line.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 24 h soak and boot capture recorded in the build ledger
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17: after the merge with dev, our TASK-3520/3521/3522 are renumbered to TASK-3528/3529/3530 and ADR-354 (DIYLESS) to ADR-357; dev created its own TASK-3520..3522 and ADR-354..356. Earlier text and commits in this task use the old ids.
<!-- SECTION:NOTES:END -->

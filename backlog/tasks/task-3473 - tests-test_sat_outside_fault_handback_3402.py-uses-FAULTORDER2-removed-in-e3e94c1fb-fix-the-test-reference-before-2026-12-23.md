---
id: TASK-3473
title: >-
  tests/test_sat_outside_fault_handback_3402.py uses FAULTORDER2 (removed in
  e3e94c1fb): fix the test reference before 2026-12-23
status: To Do
assignee: []
created_date: '2026-12-16T16:23:06Z'
updated_date: '2026-12-22T12:04:43Z'
labels:
  - test
  - sat
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1383000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/test_sat_outside_fault_handback_3402.py still uses the identifier FAULTORDER2, which was removed in commit e3e94c1fb. The orphan-ref warning refuses from 2026-12-23, so the test reference has to be fixed before that date. Facts from the coordinator, 2026-12-16, not re-verified by the architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The test no longer references FAULTORDER2 (the orphan-ref check passes on it) and the test still passes, before 2026-12-23
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Related: TASK-3456 (the orphan-ref hook test, REFUSE_FROM date). Created by the architect on the coordinator's order, plan only. Agent: Claude (otgw-architect), 2026-12-16.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

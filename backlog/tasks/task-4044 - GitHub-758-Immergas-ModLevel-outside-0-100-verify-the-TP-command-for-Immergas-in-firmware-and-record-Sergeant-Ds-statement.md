---
id: TASK-4044
title: >-
  GitHub #758 (Immergas ModLevel outside 0-100): verify the TP command for
  Immergas in firmware and record Sergeant D's statement
status: To Do
assignee:
  - '@claude-architect'
created_date: '2027-01-01 20:17'
updated_date: '2027-01-01T20:17:00Z'
labels:
  - research
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 20:16: GitHub #758 (Immergas ModLevel outside 0-100). Sergeant D replied (comment IC_kwDOEk8l_M8AAAAB7h4j_A, 21:12 local): 'we have already implemented the TP command for Immergas boilers also in the firmware, which aligns SAT integration and OTGW-SAT.' Tasks: (1) verify in firmware/OTGW-Core what the TP command for Immergas boilers does and whether it is already present; what this means for #758 (ModLevel outside 0-100) and SAT/OTGW-SAT; (2) record his statement in docs/sat/decisions/sergeant-d-corrections.md with date, quote, comment link, what it settles vs our code, task id and what stays open; (3) no public promise; BlueFlame only posts 'Thanks Sergeant D, noted.' Owner Claude-architect or OMP-architect (read-only first); priority medium/high.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verified in the firmware/OTGW-Core whether and how the TP command for Immergas boilers works and what it means for #758 and SAT/OTGW-SAT (with file:line).
- [ ] #2 Sergeant D's statement is recorded in docs/sat/decisions/sergeant-d-corrections.md with date, verbatim quote, comment link, effect vs our code, task id and what is open.
<!-- AC:END -->

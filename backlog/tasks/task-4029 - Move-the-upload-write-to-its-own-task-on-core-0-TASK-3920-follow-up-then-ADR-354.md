---
id: TASK-4029
title: >-
  Move the upload write to its own task on core 0 (TASK-3920 follow-up, then
  ADR-354)
status: To Do
assignee: []
created_date: '2027-01-01 12:33'
updated_date: '2027-01-01T12:33:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 12:31: next step according to the plan after TASK-3920 phase 1 (uploads are the cause of late OpenTherm frames: 95/96% of late frames; a task of its own was always in time, longest freeze 30.3 ms). Proposal of Claude-architect/Claude-dev-2: move the upload write to its own task on core 0; then revisit ADR-354. Link phase 1 evidence _evidence/task-3920/run1/REPORT.md and ledger _builds/task-3920-phase1-b6d2736.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The upload write runs in its own task on core 0, with evidence that late OpenTherm frames caused by uploads are gone; then ADR-354 is revisited.
<!-- AC:END -->

---
id: TASK-4030
title: >-
  Send to the boiler aborted in B2 (stall_aborts 0 -> 1), cause still a
  hypothesis
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01 12:37'
updated_date: '2027-01-01T12:37:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 12:36 (TASK-3920 phase 1 B2 window): a send to the boiler was aborted (stall_aborts 0 -> 1). The guard is also in the normal firmware; cause still a hypothesis. See check-dev2-details/Claude-dev-2 for the detail. Milestone 2.1.0; owner Claude-dev-2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The cause of the aborted send to the boiler is found and fixed, or the task notes why the guard makes it harmless; a test is red on the old code.
<!-- AC:END -->

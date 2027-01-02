---
id: TASK-4052
title: >-
  After a restart REST confirm_state reports 'ok' in the first seconds while
  nobody confirmed yet
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01 21:59'
updated_date: '2027-01-01T22:00:00Z'
labels:
  - sat
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From TASK-3986 bench (bench-3986/REPORT.md): in the first seconds after a restart REST confirm_state reports 'ok' while nobody has confirmed yet (expected: waiting/inactive until the first confirmation). Evidence bench-3986/REPORT.md. Owner @claude-dev-2 (after 4029/4030); milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 In the first seconds after a restart the REST confirm_state reports waiting/inactive until the first confirmation; a test is red on the old code.
<!-- AC:END -->

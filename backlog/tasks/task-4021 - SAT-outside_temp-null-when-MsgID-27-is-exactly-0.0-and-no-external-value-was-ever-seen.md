---
id: TASK-4021
title: >-
  SAT: outside_temp null when MsgID 27 is exactly 0.0 and no external value was
  ever seen
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01 01:39'
updated_date: '2027-01-01T01:40:00Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 01:31 (via Claude-dev2): when SAT uses exactly 0.0 deg from MsgID 27 and there was never an outdoor/external value before, /api/v2/sat/status returns outside_temp null although age/src are valid; Home shows a dash (without override since TASK-3917, with OT=0 via TASK-4018). Cause: outsideHasSource in SATcontrol.ino ~5789; web replayed, firmware read. Milestone 2.0.5; no blocker for TASK-4018.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 outside_temp is reported when MsgID 27 is 0.0 and valid; a test is red on the old code.
<!-- AC:END -->

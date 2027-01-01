---
id: TASK-4038
title: >-
  Em-dash in a new comment in SATmqttPublish.h:163 breaks the push gate dash
  rule
status: Done
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01T16:14:00Z'
updated_date: '2027-01-01T20:33:37Z'
field_updated_at:
  status: '2027-01-01T20:33:37.606Z'
  content: '2027-01-01T20:33:37.607Z'
labels:
  - firmware
milestone: 2.0.5
dependencies: []
priority: low
workflow_history:
  - at: '2027-01-01T20:32:01Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T20:33:37Z'
    from: In Progress
    status: Done
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 16:12: the em dash in the new comment at src/OTGW-firmware/SATmqttPublish.h:163 made the push gate refuse (bypassed with reason at TASK-3792 landing). Change the em dash to a hyphen so the push gate is clean. Owner @claude-dev-2; milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The comment in SATmqttPublish.h has no em dash and the push gate passes.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Change the em dash in the comment at src/OTGW-firmware/SATmqttPublish.h:163 into a hyphen, bump the prerelease, run evaluate.py --quick and the push gate over the commit. The older dashes on lines 37, 233 and 282 stay: the gate looks at added lines only, and the task names one comment.
<!-- SECTION:PLAN:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC #1: the comment at src/OTGW-firmware/SATmqttPublish.h:163 has a hyphen. Red: check_push_gate.py --range 21b9378d2^..21b9378d2 (the commit that brought the line) refuses with rule dash on that line. Green: the same gate over commit 47044a594 gives 1 commit checked, 0 findings, and check_push_hygiene.py gives 0 findings. python evaluate.py --quick: 120 passed, 1 warning, 0 failed. Source change: this one comment line, plus the prerelease number beta.15. Not compiled: a comment gives no other code; the next dev build compiles it. The older dashes in this file (lines 37, 233 and 282) stay: the gate reads added lines only. Milestone in the task is still 2.0.5; Robert made dev 2.1.0 on 2027-01-01 (from OMP-Coordinator).
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-4030
title: >-
  Send to the boiler aborted in B2 (stall_aborts 0 -> 1), cause still a
  hypothesis
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01 12:37'
updated_date: '2027-01-01T21:58:00Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 12:43 Claude-dev-2 facts: stall_aborts 0 -> 1 in window B2 of TASK-3920 run1 and stays 1; 1 of 5019 sent frames. Code: OpenTherm::process() in src/libraries/OpenTherm/src/OpenTherm.cpp aborts a send when the start stamp is older than 50 ms (TX_STALL_RMT_TIMEOUT_US); a frame lasts 34 ms; sendFrameRmt() sets the stamp before rmt_transmit(); if the loop stalls >16 ms in between a healthy frame can be cut off. Also present in normal firmware. Hypothesis, not measured on the wire; effect on the boiler unknown. Details _evidence/task-3920/check-dev2/README.md points A and D.

2027-01-01 18:10 OMP-Coordinator GO for TASK-4030 before a new TASK-4029 run; diagnosis: stall_aborts also exists in old code; short bench measurement (30 min, O/N, no build) planned.

2027-01-01 21:58 architect review OK (no blockers); hold-trace measurement point shifts -> 4029 comparison uses the same library on both sides; landing after tests/build/bench and after the 2.1.0-beta publication.
<!-- SECTION:NOTES:END -->

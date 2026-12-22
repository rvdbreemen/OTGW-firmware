---
id: TASK-3561
title: >-
  test/host/test_reboot_log_reset_raw.py: mutant MC3 fails nothing on clean
  origin/dev (class B)
status: To Do
assignee: []
created_date: '2026-12-18T08:17:28Z'
updated_date: '2026-12-22T12:06:58Z'
labels:
  - testing
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1460000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On clean origin/dev 39548b726 the host test test/host/test_reboot_log_reset_raw.py reports FIX: PASS but 'MC3 (the 0x26 flag is read after the reboot log): fails nothing, expected S1: WRONG', so RESULT: FAIL. Found 2026-12-18 while gating TASK-3537; same result on a clean detached worktree, so it is not caused by that commit. The mutation no longer changes what case S1 checks (setup() order of the 0x26 read, reboot log and initWatchDog). Fix the mutant or the case so the mutant is caught, then run the test red/green. Class B, no firmware change.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

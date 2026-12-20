---
id: TASK-3613
title: >-
  SAT test: tests/test_sat_tune_step_history_3508.py NoBehaviourChange fails on
  blank log lines only, make the old-vs-new comparison ignore them and keep the
  behaviour comparison
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-20T12:39:28Z'
updated_date: '2026-12-20T12:40:28Z'
labels:
  - test
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3607000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3612 (split off by the coordinator 2026-12-20). The AC2 class compares the tuner output of the pre-TASK-3508 SATcontrol.ino with the current one. It fails 7 times (Ran 21) on clean origin/dev. Diff run 2026-12-20 over all six scenarios (clock_raise_lower, manual_change, legacy_no_clock, simulation_switch, tuner_off_on, excluded_and_mixed): after dropping empty lines from both outputs the nonblank lines are identical (391, 184, 101, 128, 136, 150 lines), including every SATTUNED decision line; the current build only prints more empty lines (389/169/86/113/121/130 versus 368/165/83/110/119/119). So the red is blank-line noise, not numbers or decisions. No behaviour change in SAT; test only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Evidence kept in the notes: per scenario the nonblank old and new output are identical and the blank-line counts differ (the diff run above, command and output)
- [ ] #2 The comparison drops empty lines on both sides (strip() and the old output) and still compares every other line, including SATTUNED; test_identical_output and test_identical_after_a_reboot pass
- [ ] #3 Red first: a mutant that changes one SATTUNED number in the current output makes the comparison fail, so the behaviour check still bites
- [ ] #4 OTGW_3508_OLD_REV not moved and no AC2 scenario retired (coordinator condition 2026-12-20)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1) Keep the diff evidence (per scenario nonblank old == new, blank counts differ). 2) Change the NoBehaviourChange comparison to drop empty lines on both sides; keep every other line. 3) Mutant: change one SATTUNED number in the current output, the comparison must fail. 4) Light single-file runs only, native (MSVC) because WSL skips the class. Depends on the TASK-3612 test commit that makes the old build compile.
<!-- SECTION:PLAN:END -->

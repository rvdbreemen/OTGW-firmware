---
id: TASK-3613
title: >-
  SAT test: tests/test_sat_tune_step_history_3508.py NoBehaviourChange fails on
  blank log lines only, make the old-vs-new comparison ignore them and keep the
  behaviour comparison
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T12:39:28Z'
updated_date: '2026-12-22T01:33:35Z'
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
- [x] #1 Evidence kept in the notes: per scenario the nonblank old and new output are identical and the blank-line counts differ (the diff run above, command and output)
- [x] #2 The comparison drops empty lines on both sides (strip() and the old output) and still compares every other line, including SATTUNED; test_identical_output and test_identical_after_a_reboot pass
- [x] #3 Red first: a mutant that changes one SATTUNED number in the current output makes the comparison fail, so the behaviour check still bites
- [x] #4 OTGW_3508_OLD_REV not moved and no AC2 scenario retired (coordinator condition 2026-12-20)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1) Keep the diff evidence (per scenario nonblank old == new, blank counts differ). 2) Change the NoBehaviourChange comparison to drop empty lines on both sides; keep every other line. 3) Mutant: change one SATTUNED number in the current output, the comparison must fail. 4) Light single-file runs only, native (MSVC) because WSL skips the class. Depends on the TASK-3612 test commit that makes the old build compile.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Diff proof 2026-12-20 (native MSVC, old pre-3508 and current tuner built by the test class, all six NoBehaviourChange scenarios): after dropping empty lines from both outputs the remaining lines are identical, every SATTUNED decision line included: clock_raise_lower 391=391, manual_change 184=184, legacy_no_clock 101=101, simulation_switch 128=128, tuner_off_on 136=136, excluded_and_mixed 150=150. Blank lines new/old: 389/368, 169/165, 86/83, 113/110, 121/119, 130/119. So the 7 reds were blank-line noise, no number or decision differs.

Fix (local commit, test only, no bump): NoBehaviourChange compares blankless(strip(new)) with blankless(old); new test_blankless_keeps_every_other_difference pins that the helper only drops empty lines. Evidence: tests/test_sat_tune_step_history_3508.py native Ran 22 OK (was Ran 21, failures=7). Mutant (one SATTUNED mean3 value in the current output replaced by 9.99, test file temporarily edited, then restored): test_identical_output FAILED in all 6 scenarios (failures=6), so the behaviour comparison still bites. OTGW_3508_OLD_REV not moved, no scenario retired. Not verified: WSL run (the class is skipped there, no old revision found).

2026-12-22 otgw-docs: old-versus-new diff run again on origin/dev c0e1f5017. Command: a script that imports tests/test_sat_tune_step_history_3508.py, runs NoBehaviourChange.setUpClass() and compares blankless(strip(new)) with blankless(old) per scenario. Output: clock_raise_lower 391=391, manual_change 184=184, legacy_no_clock 101=101, simulation_switch 128=128, tuner_off_on 136=136, excluded_and_mixed 150=150, all identical=True; blank lines new/old 389/368, 169/165, 86/83, 113/110, 121/119, 130/119. Same counts as the 2026-12-20 run.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the diff was run again on 2026-12-22 with the same result as the notes (nonblank lines identical in all six scenarios, only blank line counts differ). AC2: blankless() is applied to both sides; the notes record native Ran 22 OK (was Ran 21 with 7 failures). AC3: recorded mutant, one SATTUNED value changed to 9.99, made test_identical_output fail in all 6 scenarios. AC4: the diff of fd7c2c1ec touches only the test file and the task file, so OTGW_3508_OLD_REV and the scenarios are unchanged.
Not verified: the class is skipped on WSL (no old revision found there); the full test and the mutant were not rerun on 2026-12-22.
<!-- SECTION:FINAL_SUMMARY:END -->

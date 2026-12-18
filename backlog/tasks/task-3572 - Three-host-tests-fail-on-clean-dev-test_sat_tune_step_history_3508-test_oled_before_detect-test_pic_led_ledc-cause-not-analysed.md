---
id: TASK-3572
title: >-
  Three host tests fail on clean dev: test_sat_tune_step_history_3508,
  test_oled_before_detect, test_pic_led_ledc (cause not analysed)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-18T12:34:15Z'
updated_date: '2026-12-18T19:44:00Z'
labels:
  - tests
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1466000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-18 during the TASK-3563 full run. Full python scripts/run_tests.py on Windows, lane f1313678f (-j 4, 586 files, 581 passed, 4 failed, 0 timeout, 1 skipped, 3417 s). Rerun on clean origin/dev 4d39b764b (no TASK-3563 change): the same three fail again: tests/test_sat_tune_step_history_3508.py (19 tests, errors=1), test/host/test_oled_before_detect.py and test/host/test_pic_led_ledc.py (both FAILED through scripts/run_tests.py; run directly as python test/host/<file> they exit with code 2, which is not analysed). The fourth failure of that run, test/host/test_reboot_log_reset_raw.py, is TASK-3561. The cause of the three is not analysed; the ground truth is the two cited runs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Cause of each of the three failures found and written in the task notes (is it the test, the environment on this Windows laptop, or the code)
- [x] #2 Each of the three passes on clean dev via python scripts/run_tests.py, or is skipped on purpose with a stated reason; the run output is quoted in the Final Summary
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-18 (session 01PxtYRTnaMA3sEabz8p4Lnp, author of TASK-3508): cause of the tests/test_sat_tune_step_history_3508.py failure found: it is the test. Its NoBehaviourChange class compiled the tuner from origin/dev as the 'old' code and asserted that this had no step history; since PR #720 merged TASK-3508 into dev that assertion fails ('origin/dev already has TASK-3508', setUpClass ERROR). Fix: the old revision is now the parent of the first commit that adds satTuneHistAdd (git log -S), and the class is skipped with a reason when that history is absent (shallow clone). Reproduced on clean dev a3662e450: 'Ran 19 tests ... FAILED (errors=1)'; after the fix: 'Ran 21 tests ... OK'. The other two failures (test_oled_before_detect, test_pic_led_ledc) are not looked at.

2026-12-18 (same session): test/host/test_oled_before_detect.py and test/host/test_pic_led_ledc.py fail because of the tests, not the Windows environment or the firmware. TASK-3531 (commit 5606f947eb, DIYLESS board) added boardHasI2cBus() (OTGW-firmware.h:1036, called in OLED.ino:536) and _ledPinValid() (OTGW-firmware.ino:818, called in _ensureLEDsInit/setLed). Both harnesses slice the real functions but not these new helpers, so the slice does not compile; their main() then returns 2 ('COMPILATION FAILED'), which is the exit code 2 seen on Windows. Reproduced on clean dev 1ba51cb709 in the Linux container: 'error: boardHasI2cBus was not declared in this scope' and 'error: _ledPinValid was not declared in this scope'. Fix: each harness now also slices the real helper from the same revision when that revision has it (an older revision without it still compiles as before); no stub re-implements it.

Run on clean dev (stash) vs fix, python scripts/run_tests.py --host-gxx (test/host harnesses need --host-gxx on Linux): old 'FAILED test/host/test_pic_led_ledc.py', 'FAILED test/host/test_oled_before_detect.py', 'files: 2 passed: 0 failed: 2'; fix 'PASS test/host/test_pic_led_ledc.py', 'PASS test/host/test_oled_before_detect.py', 'PASS tests/test_sat_tune_step_history_3508.py (21 tests)', 'files: 3 passed: 3 failed: 0'. Not run on the Windows laptop where the failures were first seen.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All three failures came from the tests falling behind the code, not from the Windows environment or the firmware. (1) tests/test_sat_tune_step_history_3508.py compared against origin/dev, which has had TASK-3508 since PR #720; it now uses the parent of the first satTuneHistAdd commit (merged in PR #725). (2) and (3) test/host/test_oled_before_detect.py and test/host/test_pic_led_ledc.py did not slice the helpers boardHasI2cBus() and _ledPinValid() that TASK-3531 (5606f947eb) added; they now slice the real helper when the revision has it. AC1: causes in the notes, reproduced on clean dev 1ba51cb709. AC2: python scripts/run_tests.py --host-gxx test_oled_before_detect test_pic_led_ledc test_sat_tune_step_history_3508 -> 'files: 3 passed: 3 failed: 0 timeout: 0 skipped: 0'; the same two harnesses on clean dev -> 'files: 2 passed: 0 failed: 2'. Remaining risk: verified on Linux only, not rerun on the Windows laptop. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

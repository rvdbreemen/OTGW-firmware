---
id: TASK-3572
title: >-
  Three host tests fail on clean dev: test_sat_tune_step_history_3508,
  test_oled_before_detect, test_pic_led_ledc (cause not analysed)
status: To Do
assignee: []
created_date: '2026-12-18T12:34:15Z'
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
- [ ] #1 Cause of each of the three failures found and written in the task notes (is it the test, the environment on this Windows laptop, or the code)
- [ ] #2 Each of the three passes on clean dev via python scripts/run_tests.py, or is skipped on purpose with a stated reason; the run output is quoted in the Final Summary
<!-- AC:END -->

---
id: TASK-2983
title: >-
  Size gate: esp32-combo app limit 99.5 % until 2026-11-29, then back to 98 %
  (Robert A1, remote telemetry in 2.0.0)
status: Done
assignee:
  - '@otgw-poc-dev'
created_date: '2026-11-20T17:19:00Z'
updated_date: '2026-11-21T05:21:00Z'
labels:
  - build
  - size
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1112000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-20 (DM A1 + coordinator session): the esp32-combo app size gate goes to 99.5 % TEMPORARILY, end date 2026-11-29 (2.0.0 stable), with a linked trim task (otgw-architect). Measured: beta.404 with the recorder 2,266,576 B = 98.8 % of the 2,293,760 B app0 slot; 99.5 % = 2,282,291 B leaves 15,715 B (~4.6 days at +3.4 KB/day).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 build.py passes 99.5 % to scripts/check_app_size.py for esp32-combo only, and only up to and including 2026-11-29; after that date it falls back to 98 % without a code change
- [x] #2 A host test proves 99.5 % before/at the end date, 98 % after it, and 98 % for every other target
- [x] #3 The code comment names the end date, Robert's decision and the trim task id
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-21: build.py app_size_fail_limit(target, today): esp32-combo -> ['99.5'] up to and including 2026-11-29 (COMBO_TEMP_FAIL_LAST_DAY), [] (= 98 %) from 2026-11-30; esp32-combo-tlsdyn ['99']; other targets []. Gate call: limit = app_size_fail_limit(target). Comment names Robert A1 and TASK-2980. Evidence: tests/test_app_size_combo_temp_limit.py loads the real build.py function and runs the real scripts/check_app_size.py: on HEAD 937d23058 build.py (stash) 'Ran 0 tests ... FAILED (errors=1)' (no app_size_fail_limit); on the change 'Ran 6 tests ... OK' (combo 21 and 29 Nov = 99.5, 30 Nov and 2027 = 98, esp32/esp32-classic 98, tlsdyn 99; the measured 2,266,576 B beta.404 image passes on 29 Nov and fails on 30 Nov; 99.6 % fails before the end date). tests/test_app_size_check.py source assertion follows the new call site: OK; tests/test_tlsdyn_env_config.py OK.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: build.py app_size_fail_limit() gives esp32-combo 99.5 % up to and including 2026-11-29 and the default 98 % from 2026-11-30 without a code change (commit 17c40c8b1). AC2: tests/test_app_size_combo_temp_limit.py runs the real build.py function and the real scripts/check_app_size.py: errors on the old build.py, 6/6 OK on the change; tests/test_app_size_check.py and tests/test_tlsdyn_env_config.py OK. AC3: the build.py comment names Robert's option A1 (2026-11-20), the end date and TASK-2980. In practice: the esp32-combo build of beta.408+810fac8 (2026-11-21 03:55) is 2,262,624 B = 98.6 % and passes; full suite on 094120bf4: 373 passed, 0 failed. Lands on dev with the lane-5e-adr push after the .63 bench.
<!-- SECTION:FINAL_SUMMARY:END -->

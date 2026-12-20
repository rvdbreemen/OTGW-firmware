---
id: TASK-3612
title: >-
  Fix red tests/test_rest_no_littlefs_on_async_tcp.py on dev: handleDiscovery
  reaches LittleFS through orphanCleanupDoneMarker on the async_tcp task
  (TASK-3582 code); note tests/test_sat_tune_step_history_3508.py red native
  Windows
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-20T12:19:33Z'
updated_date: '2026-12-20T12:20:34Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3606000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the TASK-3483 full run_tests on 2ecd7c83c and 075d261c8: tests/test_rest_no_littlefs_on_async_tcp.py fails on clean origin/dev with 'handleDiscovery -> [orphanCleanupDoneMarker]' (RestLittleFSGate.test_no_rest_handler_reaches_littlefs_through_a_helper, failures=1). The helper orphanCleanupDoneMarker() (MQTTstuff.ino, TASK-3582) reads LittleFS and is reachable from a REST handler, which the ADR gate forbids on the async_tcp task. Separate line, cause unproven: tests/test_sat_tune_step_history_3508.py is red when run natively on Windows on clean 2ecd7c83c (Ran 21, failures=7); on a WSL g++ run on the TASK-3483 tree it is Ran 21 OK (skipped=2). Not known whether the native red is the missing host compiler or a real defect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red first: the gate test fails on current origin/dev with the handleDiscovery -> orphanCleanupDoneMarker line, command and output kept in the notes
- [ ] #2 Fix: no REST handler reaches LittleFS through a helper on the async_tcp task (read moved to the loop task or served from RAM), behaviour of the one-time orphan HA discovery cleanup unchanged
- [ ] #3 Green after the fix: tests/test_rest_no_littlefs_on_async_tcp.py passes, plus the TASK-3582 tests still pass, one esp32-combo build
- [ ] #4 tests/test_sat_tune_step_history_3508.py native Windows red: cause found (compiler missing vs real failure) and noted; fixed or split into its own task
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Lane starts after TASK-3483 is on origin/dev. 1) Reproduce red: python -I tests/test_rest_no_littlefs_on_async_tcp.py on current origin/dev, keep output. 2) Read orphanCleanupDoneMarker (MQTTstuff.ino, TASK-3582) and its handleDiscovery caller; choose: cache the marker state in RAM at boot/loop task, or defer the read to the loop task. 3) Fix, rerun the gate test and the 3582 tests, one esp32-combo build. 4) Separate line: find out why tests/test_sat_tune_step_history_3508.py is red native Windows (compiler vs defect).
<!-- SECTION:PLAN:END -->

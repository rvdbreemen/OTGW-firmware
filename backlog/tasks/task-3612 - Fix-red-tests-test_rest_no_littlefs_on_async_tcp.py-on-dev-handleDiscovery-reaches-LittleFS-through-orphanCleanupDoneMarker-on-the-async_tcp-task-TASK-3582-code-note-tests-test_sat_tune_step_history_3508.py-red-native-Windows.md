---
id: TASK-3612
title: >-
  Fix red tests/test_rest_no_littlefs_on_async_tcp.py on dev: handleDiscovery
  reaches LittleFS through orphanCleanupDoneMarker on the async_tcp task
  (TASK-3582 code); note tests/test_sat_tune_step_history_3508.py red native
  Windows
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T12:19:33Z'
updated_date: '2026-12-22T01:32:57Z'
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
- [x] #1 Red first: the gate test fails on current origin/dev with the handleDiscovery -> orphanCleanupDoneMarker line, command and output kept in the notes
- [x] #2 Fix: no REST handler reaches LittleFS through a helper on the async_tcp task (read moved to the loop task or served from RAM), behaviour of the one-time orphan HA discovery cleanup unchanged
- [x] #3 Green after the fix: tests/test_rest_no_littlefs_on_async_tcp.py passes, plus the TASK-3582 tests still pass, one esp32-combo build
- [x] #4 tests/test_sat_tune_step_history_3508.py native Windows red: cause found (compiler missing vs real failure) and noted; fixed or split into its own task
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Lane starts after TASK-3483 is on origin/dev. 1) Reproduce red: python -I tests/test_rest_no_littlefs_on_async_tcp.py on current origin/dev, keep output. 2) Read orphanCleanupDoneMarker (MQTTstuff.ino, TASK-3582) and its handleDiscovery caller; choose: cache the marker state in RAM at boot/loop task, or defer the read to the loop task. 3) Fix, rerun the gate test and the 3582 tests, one esp32-combo build. 4) Separate line: find out why tests/test_sat_tune_step_history_3508.py is red native Windows (compiler vs defect).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fix 2026-12-20 (local commit, beta.681 provisional, not built, not pushed). Cause: restAPI.ino GET discovery status called orphanCleanupDoneMarker() (MQTTstuff.ino), which runs LittleFS.exists() on the async_tcp task. Fix: new RAM-only orphanCleanupDoneCached() used by REST; checkOrphanCleanupAutoStart() (loop task) now calls orphanCleanupDoneMarker() before the uptime wait. That function reads LittleFS once and caches (sOrphanCleanupMarker -1 -> 0/1, set to 1 by writeOrphanCleanupMarker), so the prime costs one read per boot, not one per drip tick.

Evidence (host): tests/test_rest_no_littlefs_on_async_tcp.py on origin/dev 2ef654f58: Ran 7 FAILED (failures=1, handleDiscovery -> orphanCleanupDoneMarker); with the fix Ran 7 OK, native and WSL. New tests/test_orphan_cleanup_done_cached_3612.py: Ran 3 FAILED (failures=3) with the patch reverted, Ran 3 OK with it. tests/test_orphan_discovery_cleanup.py (TASK-3582): Ran 9 OK native and WSL. Not verified: firmware build, runtime on a unit.

3508 line (AC4), findings 2026-12-20: tests/test_sat_tune_step_history_3508.py NoBehaviourChange builds the pre-3508 SATcontrol.ino (found by git history, rev 566aa06cf-parent chain via satTuneHistAdd) and compiles it against the CURRENT SATcurveTune.h. Two separate causes. (1) Since TASK-3483 removed the 7-day advice types from SATcurveTune.h and the advice stubs from the shared selftune test, that old source no longer compiled on any machine with a compiler and full git history (MSVC: SatAdvice, SAT_CA_DAYS, satAdviceNoteHour not found; setUpClass ERROR, Ran 19). Fixed in the test: the old build now uses SATcurveTune.h of the same old commit plus three no-op advice stubs; it compiles again. WSL here skipped the class (rev None: git cannot read the worktree), so the break was only visible natively. (2) Separate and older: with the compile fixed the class fails 7 times (Ran 21), exactly the 7 failures seen on clean 2ecd7c83c before TASK-3483. The first differing lines are SATTUNE/SATTUNEH log lines (an extra empty element and changed text such as wmean3), i.e. the reference output of the pre-3508 commit is stale after later tuner log changes; the test docstring says to retire the scenario or move OTGW_3508_OLD_REV then. Not fixed here: needs a decision (move the pinned old revision, or retire AC2 scenarios). Not verified: that the 7 diffs are only log text and no decision change.

Rebase 2026-12-20 13:5x onto origin/dev d3c6596a3 (beta.676 of TASK-3213): re-applied the real diff (MQTTstuff.ino, restAPI.ino, OTGW-firmware.h, new test, 3508 test) with 3-way apply, took origin banner on the three banner conflicts, re-bumped to beta.681. A first build on the older base abacaa6d4 (BUILD-EXIT 0, RAM 145644 B, Flash 2314839 B) is void for the push; the posted zip is built from the pushed HEAD.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: on origin/dev 2ef654f58 tests/test_rest_no_littlefs_on_async_tcp.py ran 7 with 1 failure (handleDiscovery -> orphanCleanupDoneMarker), recorded in the notes. AC2: REST reads the RAM-only orphanCleanupDoneCached() (restAPI.ino:2035) and the loop task reads the marker first (MQTTstuff.ino:4665). AC3: the gate test ran 7 OK and tests/test_orphan_cleanup_done_cached_3612.py ran 3 OK on c0e1f5017 on 2026-12-22; the TASK-3582 tests ran 9 OK per the notes; the build ledger of 2.0.0-beta.681+93ec4d6 has the esp32-combo build with BUILD-EXIT 0. AC4: cause recorded in the notes; the compile break is fixed in 93ec4d6fe, the blank line failures became TASK-3613.
Not verified: the discovery status response on a real unit; the unchanged one-time cleanup rests on host tests.
<!-- SECTION:FINAL_SUMMARY:END -->

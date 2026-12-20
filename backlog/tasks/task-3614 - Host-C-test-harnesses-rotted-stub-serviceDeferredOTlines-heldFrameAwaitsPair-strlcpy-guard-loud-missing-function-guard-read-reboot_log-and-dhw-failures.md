---
id: TASK-3614
title: >-
  Host C++ test harnesses rotted: stub
  serviceDeferredOTlines/heldFrameAwaitsPair, strlcpy guard, loud
  missing-function guard, read reboot_log and dhw failures
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T13:17:26Z'
updated_date: '2026-12-20T13:45:01Z'
labels:
  - tests
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3608000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
WSL g++ sweep of test/host on 2026-12-20: test_boiler_unsupported_origin, test_local_frame_consumers, test_raw_passthrough do not compile (serviceDeferredOTlines, heldFrameAwaitsPair not declared; OTGW-Core.ino:584, :6600, :6632), the first two also hit strlcpy extern/static in WSL glibc. test_reboot_log_reset_raw is RESULT FAIL, test_dhw_water_meter compile failed, cause unread. The laptop run counts them skipped (no native host compiler), so the rot stayed hidden. Test-only; a real firmware bug stops the work and goes to the coordinator first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The 3 harnesses compile again, each fix one commit, red output on dev before and green after (WSL g++)
- [x] #2 strlcpy clash guarded and the choice explained
- [x] #3 test_reboot_log_reset_raw and test_dhw_water_meter failures read, fixed test-only or reported as real bug before touching src
- [x] #4 test_local_recording_redaction listed as NEEDS-VS with the exact MSVC command for otgw-docs
- [x] #5 (a) scripts/host_cpp_sweep.py runs test/host/test_*.py one at a time (WSL on Windows) with a result table and exits non-zero when one FAILs, shown with a deliberately broken harness copy; (b) run_tests prints the NAMES of skipped host C++ tests
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Sweep 2026-12-20 (WSL g++, one file at a time, light): test/host 37 files, 29 green, 5 rotted (fixed here), 1 MSVC-only (local_recording_redaction), 1 tool (ha_discovery_payload_diff.py, takes arguments, not a test).

Harness 1 test_boiler_unsupported_origin: red = core.inc:86 'serviceDeferredOTlines was not declared' + 'strlcpy declared extern and later static' (glibc 2.38 declares strlcpy). Fix: optional slices for the TASK-3578 park (OT_DEFER block, heldFrameAwaitsPair, deferOTline, drainDeferredOTlines, serviceDeferredOTlines, processOTnonFrameLine), forward declaration, '#define strlcpy host_strlcpy' before the stub (macro chosen over -fpermissive: it keeps the stub and the sliced firmware code on the same symbol on any libc and hides no other error). Green: RESULT PASS. Harness 2 test_local_frame_consumers imports those slices: same two-line driver fix, RESULT PASS. Harness 3 test_raw_passthrough: red = raw_passthrough.inc:103 same undeclared; fix = one no-op stub next to the processOT stub, RESULT PASS.

test_reboot_log_reset_raw: red = FIX PASS but MC3 'fails nothing, expected S1: WRONG', RESULT FAIL. NOT a firmware bug: S1 still holds (disarm 1006, read 1031, reboot log 9279). TASK-3531 (5606f947e) re-indented the 0x26 read and added a second read in the stale-hint branch, so the mutant replace strings matched nothing. Mutant now removes both reads and reads after updateRebootLog(): fails S1, RESULT PASS.

test_dhw_water_meter: red = gen_disc_mqtt.inc:112 'markMQTTConfigPendingImpl was not declared', COMPILATION FAILED (discovery FIX), RC=2. NOT a firmware bug: TASK-3579 (8cf4b3470) split the discovery walk into markMQTTConfigPendingImpl(). Harness cuts the helper (optional) and stubs isBoilerMsgIdAckedRead/AckedWrite/isThermostatMsgIdSentWrite (never reached: markAll passes includeUnseen=true); the 'clearMQTTConfigDone() queues the non-OT ids again' check now accepts the helper when each caller (markAll, markSeen) requeues. Green: RESULT PASS, 34 mutants fail their expected cases.

test_local_recording_redaction (MSVC only, find_vcvars): not runnable in WSL ('vswhere.exe not found'). Runs natively on this Windows laptop: cd to the repo root, then 'python test/host/test_local_recording_redaction.py' in Git Bash or PowerShell with Visual Studio Build Tools installed. Result 2026-12-20: all 5 mutants fail exactly their cases, RESULT: PASS, exit 0. So it is not rotted; for otgw-docs the NEEDS-VS command is exactly that one line.

Guard proposal (AC3), findings: these harnesses already fail loudly when a compiler exists (COMPILATION FAILED, RC=2, never counted as a pass). The silence is one layer up: run_tests counts a host C++ test as skipped on a machine without g++/MSVC (this laptop has MSVC only for some), so red stayed invisible. A grep of the cut region for called-but-unstubbed functions would be heuristic (macros, member calls) and has false positives. Proposal: (1) a sweep script in scripts/ that runs test/host/*.py in WSL one at a time and prints the table above, run by the coordinator's test slot before a beta; (2) run_tests prints the NAMES of skipped host tests, not only the count. Needs maintainer/coordinator OK, so AC3 is not ticked.

AC3 rewrite 2026-12-20 14:43 (coordinator allowed). ORIGINAL AC3 text: 'A cheap guard makes a harness fail loudly when a cut-out region calls a function it neither cuts nor stubs, red on a mutant'. Reason: the grep guard is heuristic (macros, member calls, false positives); the harnesses already fail loudly when a compiler exists, the silence is that a machine without g++ skips them.

AC3 (b) already exists: scripts/run_tests.py skip_report() (TASK-3538) prints '!! HOST C++ TESTS SKIPPED: N tests in M files' and one line per file, up to 60. Evidence 2026-12-20: 'python scripts/run_tests.py --no-host f88_overflow' prints 'PASS 0.6s tests/test_ps_summary_f88_overflow.py (2 tests, skipped=2)' then '!!   tests/test_ps_summary_f88_overflow.py  (2)'. Nothing to change; found by reading before building a duplicate.

AC3 (a) done: scripts/host_cpp_sweep.py + a paragraph in docs/guides/test-runner.md. Green: 'python scripts/host_cpp_sweep.py cmd_queue_drop banner_board' -> PASS PASS, 'PASS 2, FAIL 0', exit 0. Red: a copy of test_cmd_queue_drop (py+cpp, renamed test_zz_broken) with one line 'void zzBrokenCall() { thisFunctionDoesNotExist(); }' appended: 'FAIL 1.8s test_zz_broken.py ... test_zz_broken.cpp:309:23: error: thisFunctionDoesNotExist was not declared in this scope', 'PASS 1, FAIL 1', exit 1; the copy was deleted afterwards (git status clean). NEEDS-VS is reported as its own status, not as a failure. Not verified: the script on a Linux host (only WSL on Windows run).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: three harnesses (test_boiler_unsupported_origin, test_local_frame_consumers, test_raw_passthrough) red on dev with 'serviceDeferredOTlines was not declared' (WSL g++), green RESULT PASS, one commit each, pushed in 38c3e8c35. AC2: strlcpy by '#define strlcpy host_strlcpy', reason in the notes. AC3: test_reboot_log_reset_raw (stale mutant after TASK-3531) and test_dhw_water_meter (TASK-3579 split) fixed test-only, both RESULT PASS; neither is a firmware bug. AC4: test_local_recording_redaction runs natively, 'python test/host/test_local_recording_redaction.py' from the repo root, RESULT PASS. AC5 (rewritten by coordinator 14:43, reason: the grep guard is heuristic): (b) already exists in run_tests (TASK-3538), output quoted in notes; (a) scripts/host_cpp_sweep.py red/green shown with a broken harness copy. Not verified: the sweep script on a Linux host; test_local_recording_redaction and the 5 harnesses on the NAS (g++ in python:3.12-alpine).
<!-- SECTION:FINAL_SUMMARY:END -->

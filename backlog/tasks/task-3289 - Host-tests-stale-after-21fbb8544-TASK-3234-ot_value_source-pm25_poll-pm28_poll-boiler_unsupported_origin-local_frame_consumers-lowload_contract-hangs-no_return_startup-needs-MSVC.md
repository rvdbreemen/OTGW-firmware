---
id: TASK-3289
title: >-
  Host tests stale after 21fbb8544 (TASK-3234): ot_value_source, pm25_poll,
  pm28_poll, boiler_unsupported_origin, local_frame_consumers; lowload_contract
  hangs; no_return_startup needs MSVC
status: Done
assignee: []
created_date: '2026-12-06T16:07:00Z'
updated_date: '2026-12-06T17:35:00Z'
labels:
  - tests
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1264000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Clean origin/dev df9487b6a: 6 of 7 host tests fail. 21fbb8544 (TASK-3234, 2026-12-03) rewrote OTGW-Core.ino; the tests slice it by literal markers that moved. ot_value_source: 8-space indent assertion. pm25/pm28: _cut start 'if (cntOTmessagesprocessed == 1) {' gone. boiler_unsupported_origin/local_frame_consumers: C3861 printAndPublishOTframe (:6194) not in the sliced core.inc. lowload_contract: no verdict in 150 s. no_return_startup: vswhere.exe not recognized (env). Evidence: OTGW-field-data/_comms/cleandev_test_*.txt.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The 5 stale tests call the real code at its new place and are green, each also red on a mutant
- [x] #2 lowload_contract hang verdict on clean dev (600 s run)
- [x] #3 no_return_startup verdict once vswhere resolved
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Local lane lane/task-stale3234. Green after harness updates (tests only, no src): test_ot_value_source 9 tests OK; test_sat_pm25_poll 16 OK; test_sat_pm28_poll 7 OK; test_boiler_unsupported_origin PASS; test_local_frame_consumers default run PASS (3 models). Red evidence on clean dev: _comms/cleandev_test_*.txt. RESIDUAL 1: test_local_frame_consumers --old-rev de6b13ebe verdict FAIL: mutants MA/MB/MR/ME fail fewer cases than listed (A1,A2,A5,R5 no longer discriminate) and the OLD-vs-FIX part lists drift; ML/MN/MH/MG exact. Needs analysis (21fbb8544 changed when the delayed frame is printed). RESIDUAL 2: test_sat_no_return_startup fails on a real C++ compile error (satNotifyBoilerFrameSeen not found, braces from slicing), not vswhere. RESIDUAL 3: test_sat_lowload_contract no verdict in 600 s on clean dev (timeout exit 124), not fixed. Evidence _comms/stale_*.txt.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Pushed d1ea8de03 on origin/dev (3 commits, tests and task files only, 0 files under src/ or safeboot/, no bump). AC1: the 5 stale host tests slice the real code at its new place after 21fbb8544 (TASK-3234): run_tests on the 6 touched files 'files: 6 passed: 6 failed: 0 timeout: 0 skipped: 0' (re-run after the rebase, 47.9 s); red on clean dev df9487b6a in _comms/cleandev_test_*.txt; test_local_frame_consumers --old-rev de6b13ebe RESULT: PASS with all 14 verdict lines yes, new mutants MK and MKE red on exact case lists, MA/MB/ME/MR lists corrected because A1/A2/A5/R5 are kept out by two guards (B-only branch TASK-1391 plus boilerEvidence). AC2: test_sat_lowload_contract is not a hang: alone it ran 'Ran 35 tests in 435.222s OK (skipped=1)', runtime 435.6 s, missing LL ids none; its earlier failures were the no_return_startup compile error. AC3: test_sat_no_return_startup was not vswhere (that line is harmless noise); its feed-hook slice end marker moved to a two-space close in printAndPublishOTframe(); now 20 tests OK. evaluate.py --quick: 111 checks, 104 passed, 0 failed. Not verified: CI/NAS full-suite run, and the exit-0-with-failures report of a docs run (run_tests.py returns 1 on a failed file, measured exit=1; cause is in the caller, not reproduced). Follow-up: TASK-3290 (run_tests never runs the --old-rev proofs).
<!-- SECTION:FINAL_SUMMARY:END -->

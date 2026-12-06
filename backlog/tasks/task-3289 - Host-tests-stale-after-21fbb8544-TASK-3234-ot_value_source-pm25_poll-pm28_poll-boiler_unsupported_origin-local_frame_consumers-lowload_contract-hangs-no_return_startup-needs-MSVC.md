---
id: TASK-3289
title: >-
  Host tests stale after 21fbb8544 (TASK-3234): ot_value_source, pm25_poll,
  pm28_poll, boiler_unsupported_origin, local_frame_consumers; lowload_contract
  hangs; no_return_startup needs MSVC
status: In Progress
assignee: []
created_date: '2026-12-06T16:07:00Z'
updated_date: '2026-12-06T16:22:00Z'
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
- [ ] #1 The 5 stale tests call the real code at its new place and are green, each also red on a mutant
- [ ] #2 lowload_contract hang verdict on clean dev (600 s run)
- [ ] #3 no_return_startup verdict once vswhere resolved
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Local lane lane/task-stale3234. Green after harness updates (tests only, no src): test_ot_value_source 9 tests OK; test_sat_pm25_poll 16 OK; test_sat_pm28_poll 7 OK; test_boiler_unsupported_origin PASS; test_local_frame_consumers default run PASS (3 models). Red evidence on clean dev: _comms/cleandev_test_*.txt. RESIDUAL 1: test_local_frame_consumers --old-rev de6b13ebe verdict FAIL: mutants MA/MB/MR/ME fail fewer cases than listed (A1,A2,A5,R5 no longer discriminate) and the OLD-vs-FIX part lists drift; ML/MN/MH/MG exact. Needs analysis (21fbb8544 changed when the delayed frame is printed). RESIDUAL 2: test_sat_no_return_startup fails on a real C++ compile error (satNotifyBoilerFrameSeen not found, braces from slicing), not vswhere. RESIDUAL 3: test_sat_lowload_contract no verdict in 600 s on clean dev (timeout exit 124), not fixed. Evidence _comms/stale_*.txt.
<!-- SECTION:NOTES:END -->

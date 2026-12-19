---
id: TASK-3372
title: >-
  Host tests: the strlcpy stub in test_remote_telemetry_no_mac_hostname and
  test_remote_telemetry_optin_state clashes with glibc 2.39 (g++ run compiles 0
  tests)
status: To Do
assignee: []
created_date: '2026-12-10T12:32:19Z'
updated_date: '2026-12-19T14:03:08Z'
labels:
  - testing
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1313000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the bench-tester in the g++ run of the remote telemetry test family for TASK-3363 (WSL, g++ 13.3.0, glibc 2.39; reported by the coordinator 2026-12-10 13:31, not reproduced by me yet): two files fail to compile on g++ before and after the TASK-3363 change and run 0 tests: tests/test_remote_telemetry_no_mac_hostname.py (stub at line 43) and tests/test_remote_telemetry_optin_state.py (stub at line 50). Reported error: strlcpy was declared extern and later static. The test stubs define "static size_t strlcpy(...)"; glibc 2.39 declares strlcpy itself, so the static redefinition clashes. On the laptop (MSVC) the stub is needed, on older glibc it was not a clash. About 8 test files define a static strlcpy stub (grep "static .*strlcpy" in tests and test); only the two above were reported as failing, the others were not checked here. This is a harness fix only: no firmware change. Wanted: the stubs compile on MSVC and on g++ with glibc 2.39 (for example by guarding the stub the way the other files do, or by a differently named helper), checked by a g++ run on the NAS or WSL.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Both files compile and run their tests on g++ (WSL or NAS, glibc 2.39) and still on MSVC; the run output with the test counts is in the Final Summary
- [ ] #2 The other test files that define a static strlcpy stub are compiled on g++ glibc 2.39 as well; any that fail are fixed in the same way or listed as a follow-up
- [ ] #3 No change under src/; python scripts/run_tests.py shows no new failure
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
CORRECTION of the description: it says about 8 test files define a static strlcpy stub; the count is 41 (grep -rlE "static .*strlcpy" tests test, run 2026-12-10 13:32 in the TASK-3363 lane). Besides the two reported failing files, tests/test_sat_telemetry_wire.py is also in the telemetry area; whether any of the other 38 fail on g++ with glibc 2.39 is not known, only the 52-file remote telemetry run was reported (50 pass, these two fail). AC2 therefore means a g++ compile pass over all 41, not a spot check.

Milestone set by Robert, interactive CLI, before 15:01 (table 'Milestones' answered 'Ja, zo toepassen')
<!-- SECTION:NOTES:END -->

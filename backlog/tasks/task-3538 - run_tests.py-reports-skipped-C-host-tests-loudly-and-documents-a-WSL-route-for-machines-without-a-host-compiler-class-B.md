---
id: TASK-3538
title: >-
  run_tests.py reports skipped C++ host tests loudly and documents a WSL route
  for machines without a host compiler (class B)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-18T05:11:22Z'
updated_date: '2026-12-22T01:32:18Z'
labels:
  - tests
  - tooling
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1458000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-18 while working on TASK-3537: this Windows laptop has no host C++ compiler in PATH (g++, clang++ and cl are absent), so every host test that compiles C++ ends in a silent skip (OK (skipped=1)); 72 test files under tests/ mention g++ or clang++ (list: OTGW-field-data not used, see task notes). scripts/run_tests.py already prints skipped=N per file and a total SKIP count, but a green run reads as full coverage. WSL on this machine has python3 and g++, and the tests ran there with: MSYS2_ARG_CONV_EXCL='*' wsl.exe -e python3 /mnt/d/<repo path>/tests/<test>.py (Git Bash needs the path-conversion switch off). Do not claim C++ host results from this laptop before this is solved.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 run_tests.py prints a loud summary line naming every test file that skipped for lack of a host C++ compiler
- [x] #2 A documented route (WSL or other) in docs/guides runs the C++ host tests on a machine without a native compiler, with the exact command and a verified run
- [x] #3 evaluate.py --quick states when C++ host tests were skipped
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC1, AC2, AC3 landed in 692a04e65: run_tests.py counts skipped tests and prints the loud block, evaluate.py --quick prints the host C++ line, docs/guides/test-runner.md has the WSL route with the verified run. Open before Done: the full-suite measurement (how many tests skip on a machine without a compiler); it waits for a quiet machine (CPU under 60 percent, no other sweep).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: scripts/run_tests.py skip_report() prints '!! HOST C++ TESTS SKIPPED' with the test and file counts and the file names (at most 60). AC2: docs/guides/test-runner.md gives the WSL command and a run of 2026-12-19 (7 tests OK in WSL). AC3: evaluate.py check_host_cxx_tests() prints a line on every run. Code checked on origin/dev c0e1f5017 on 2026-12-22.
Not verified: the full-suite skip count was not measured. Limit: that evaluate.py line looks only for g++ and clang++, while some tests also fall back to MSVC, so it can say tests skip when they run with cl. Follow-up: TASK-3645 (one shared compiler pick).
<!-- SECTION:FINAL_SUMMARY:END -->

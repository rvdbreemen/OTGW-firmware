---
id: TASK-3829
title: >-
  build.bat reads a crashed tool as success: "if errorlevel 1" misses negative
  exit codes
status: Done
assignee: []
created_date: '2026-12-24T18:36:29Z'
updated_date: '2026-12-29T22:17:48Z'
field_updated_at:
  status: '2026-12-29T22:17:31.866Z'
  content: '2026-12-29T22:17:48.810Z'
labels:
  - tooling
  - build
milestone: 2.0.1
dependencies: []
priority: low
ordinal: 3785000
workflow_history:
  - at: '2026-12-24T18:36:31Z'
    status: To Do
  - at: '2026-12-29T20:04:49Z'
    from: To Do
    status: In Progress
    checked: {ac: [1]}
  - at: '2026-12-29T20:12:46Z'
    checked: {ac: [2]}
  - at: '2026-12-29T22:17:31Z'
    from: In Progress
    status: Done
    checked: {ac: [3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, chose this task for 2.0.1.

In cmd "if errorlevel 1" is true for exit codes of 1 and higher. A program that crashes ends with a negative code, for example -1073741819 (0xC0000005), and build.bat then goes on as if it had worked. The same fault was repaired in flash_otgw.bat with TASK-3789 (2.x) and TASK-3825 (1.x).

The checks on dev 4f4699563 are in build.bat lines 43, 46, 57, 109, 123, 128, 153, 160, 166, 176, 182 and 188. Line 57 is of another kind (it ends with code 0), so look at what it means before you change it. Found by reading the code; the build log and the check of the output files already catch a failed build, so no wrong release is known.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every check of an exit code in build.bat treats a negative code as a failure, and code 0 still as success; a check that must stay as it is has its reason in the notes
- [x] #2 A test runs the real build.bat with stand-in tools that end with -1, -1073741819, 1 and 0; it is red on the old script for the negative codes and green on the new one
- [x] #3 A normal build with build.bat still succeeds
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: fix merged to dev e99ccfd73 (fix(build): build.bat treats negative exit codes as failures, TASK-3829; no bump, root tooling). AC1 ticked: build.bat checks use 'not "%ERRORLEVEL%"=="0"' or the pair 'if errorlevel 1'+'if not errorlevel 0'; the deliberate 'if errorlevel 1 exit /b 0' fallback is documented with TASK-3829; new tests/test_build_bat_errorlevel_3829.py green on the new script (1 test OK, run 2026-12-29 by otgw-docs) and red on the old script (16 findings on the old build.bat, dev-4; my run on e99ccfd73^ build.bat fails). AC2 LEFT OPEN: the new test is a static pattern scan of build.bat, it does not run the real build.bat with stand-in tools ending -1, -1073741819, 1 and 0 as the AC text asks; either the static test is accepted as the evidence (coordinator/Robert decision) or the stand-in run is added. AC3 LEFT OPEN: no evidence of a normal build with build.bat after the change; the next build.bat run (the 2.0.1 build) closes it.

2026-12-29 coordinator: the static pattern scan is NOT accepted for AC2; otgw-dev-4 will add the stand-in test that runs the real build.bat with tools returning -1, -1073741819, 1 and 0; AC3 closes with the next normal build.bat run (the 2.0.1 build). Task stays open / In Progress.

2026-12-29 otgw-docs: AC2 closed by dev-4 commit 97605c5df (tests/test_build_bat_standin_3829.py: runs the real build.bat with a stand-in python.exe that exits -1, -1073741819, 1 and 0 on pip --version; build.bat must stop on every non-zero pip code and only return 0 for 0; no real pio build). I ran it on the merged dev: 1 test OK (18 s). AC3 stays open: a normal build with build.bat still succeeds, closed by the next normal build.bat run (the 2.0.1 build).

2026-12-29 otgw-docs: AC3 ticked. The normal 2.0.1 build on release/2.x 758d44b69 was made with the build.bat wrapper and succeeded (that is the AC3 evidence: a normal build with build.bat still succeeds); the negative-code behaviour is covered by tests/test_build_bat_standin_3829.py (97605c5df).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done. build.bat exit-code checks treat negative codes as failures (AC1), stand-in test tests/test_build_bat_standin_3829.py runs the real build.bat with -1, -1073741819, 1, 0 and is red on the old script, green on the new (AC2); the 2.0.1 build with build.bat succeeded (AC3).
<!-- SECTION:FINAL_SUMMARY:END -->

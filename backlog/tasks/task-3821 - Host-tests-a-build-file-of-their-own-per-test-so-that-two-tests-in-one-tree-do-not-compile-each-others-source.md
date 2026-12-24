---
id: TASK-3821
title: >-
  Host tests: a build file of their own per test, so that two tests in one tree
  do not compile each other's source
status: To Do
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-24T12:56:45Z'
labels:
  - testing
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3777000
workflow_history:
  - at: '2026-12-24T12:56:45Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Six test files give `host_cxx_build()` the shared folder `test/host/generated` as work folder (`workdir=GEN`). The function writes the compile command to `_compile_host.bat` in that folder. When two of these tests run at the same time in one tree, one test can run the compile command of the other. It then stops with code 2 ("COMPILATION FAILED") although nothing is wrong.

Evidence:
- 2026-12-24 13:03:45, eab86695c, full RC2 test run: `test/host/test_oled_before_detect.py` rc=2; its log shows that `test_pic_banner_recovery.cpp` was compiled. `test_pic_banner_recovery.py` ran in the same seconds.
- 13:04:37 and 13:04:43, same commit, one after another: both rc=0.
- Place in the code: `test/host/test_ot_reserved_range.py:87` (`bat = workdir / "_compile_host.bat"`).
- Logs: `OTGW-field-data/_evidence/rc2-full/oled/`.

Risk today: a false alarm, no hidden fault. Each of these tests removes its own program before it builds.

Robert, interactive in the coordinator session, 13:50 on 2026-12-24: "Ja, vóór RC3 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Two host tests that run at the same time in one tree never use the same compile command file or object file.
- [ ] #2 A test starts two such builds at the same time and is red on the old code and green on the new code.
- [ ] #3 The files that write in `test/host/generated` give the same result before and after the change.
<!-- AC:END -->

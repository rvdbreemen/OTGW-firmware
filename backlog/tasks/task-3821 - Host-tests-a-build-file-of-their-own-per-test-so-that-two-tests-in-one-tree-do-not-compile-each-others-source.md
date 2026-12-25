---
id: TASK-3821
title: >-
  Host tests: a build file of their own per test, so that two tests in one tree
  do not compile each other's source
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-24T12:56:45Z'
updated_date: '2026-12-25T13:29:34Z'
field_updated_at:
  status: '2026-12-25T13:29:34.516Z'
  content: '2026-12-25T13:29:34.516Z'
labels:
  - testing
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3777000
workflow_history:
  - at: '2026-12-24T12:56:45Z'
    status: To Do
  - at: '2026-12-25T08:55:01Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T08:55:03Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3]}
  - at: '2026-12-25T13:29:34Z'
    from: In Review
    status: Done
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
- [x] #1 Two host tests that run at the same time in one tree never use the same compile command file or object file.
- [x] #2 A test starts two such builds at the same time and is red on the old code and green on the new code.
- [x] #3 The files that write in `test/host/generated` give the same result before and after the change.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25: picked up by otgw-dev-2. Checked on 240132f1c: the fixed name is in test/host/test_ot_reserved_range.py:87; six files pass workdir=GEN (test_banner_board_mode, test_oled_before_detect, test_ot_reserved_range, test_pic_banner_recovery, test_replay_frame_guards, test_slave_config_evidence).

2026-12-25 otgw-dev-2: Commit a14d30ded on lane/host-test-3821, base 240132f1c, on dev with beta.883 (merge 63b832636). host_cxx_build() in test/host/test_ot_reserved_range.py puts the compile command file and the object files in a temporary folder of their own for every build and removes it afterwards. New test: tests/test_hostcc_two_builds_3821.py. Test code only, no firmware change, no beta number.

Two real builds with one work folder, both held until each has written its command: red on the old helper (rc=1, the build of first.cpp compiled second.cpp), green on the new one (rc=0, 2 tests). Every program prints the number of its own source.

The six files that write in test/host/generated ran at the same time in one tree, three rounds: 18 of 18 rc=0. (The old code was not run that way; the red is the test above and the failure in the full run of RC2.)

All 49 test files that use the helper ran again: rc=0 for all, and the text of 48 is the same as in the full run of 240132f1c, apart from times and paths. For test/host/test_sat_pid_derivative.py the text of the earlier run was overwritten by a test with the same file name; its exit code was 0 before and is 0 now.

tests/test_hostcc.py is red on 240132f1c with and without this change: it names tests/test_tcp_port_reuse_3812.py. The repair is 95b130036 (on dev with beta.883). evaluate.py --quick: 112 passed, 0 failed.

Not verified: a run with g++ or clang++. That path of the helper is not changed and writes no command file. The PowerShell scripts in test/host were read, not run together: no two of them share a command file or a source name.

- #1 "Two host tests that run at the same time in one tree never use": the test above and the 18 of 18 runs.
- #2 "A test starts two such builds at the same time": red_old_helper.log and green_new_helper.log.
- #3 "The files that write in `test/host/generated` give the same result": the comparison above.

Evidence: OTGW-field-data/_evidence/task-3821/ (result.txt, run.py, one log per run).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Every host test now compiles with a command file and object files of its own, so two tests in one tree cannot compile each other's source. On dev in a14d30ded.

- #1: two real builds at the same time, and 18 of 18 runs of the six files that share a folder: rc 0.
- #2: tests/test_hostcc_two_builds_3821.py is red on the old helper (it compiled the other source) and green on the new one, 2 tests.
- #3: the 49 files that use the helper have the same result as before; for one of them only the exit code could be compared.

Evidence: OTGW-field-data/_evidence/task-3821/. Test code only, no firmware change, so there is no beta and no field signal to wait for. Not verified: g++ and clang++; that path did not change.
<!-- SECTION:FINAL_SUMMARY:END -->

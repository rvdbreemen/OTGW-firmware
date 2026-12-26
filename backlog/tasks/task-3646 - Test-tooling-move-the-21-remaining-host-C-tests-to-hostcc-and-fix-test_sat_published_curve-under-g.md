---
id: TASK-3646
title: >-
  Test tooling: move the 21 remaining host C++ tests to hostcc and fix
  test_sat_published_curve under g++
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T16:13:38Z'
updated_date: '2026-12-26T08:56:46Z'
field_updated_at:
  status: '2026-12-24T01:37:17.104Z'
  assignee: '2026-12-24T01:37:17.104Z'
  content: '2026-12-26T08:56:46.885Z'
labels:
  - tooling
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 3637000
workflow_history:
  - at: '2026-12-24T08:41:37Z'
    checked: {ac: [4]}
  - at: '2026-12-25T13:29:28Z'
    checked: {ac: [3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3645, two open points, both found by otgw-docs on 2026-12-21 (origin/dev fc8509c35 plus the local TASK-3645 commits).

Point 1, 21 test files still choose their own host compiler. After TASK-3645 the four exported compile_cpp copies (test_sat_pwm_override, test_sat_published_curve, test_sat_curve_selftune, test_ot_log_order) call tests/hostcc.py. A grep for 'for cc in (', 'which(cc)' or 'which(g++)' still finds 21 other test files with their own loop (among them test_sat_follow_thermostat, test_sat_power_energy, test_sat_pressure_health, test_sat_tail_percentile, test_sat_ws_event_ring, test_board_hint_no_nvs_3537, test_board_profile_equivalence, test_espmqttclient_nodelay and the test_remote_telemetry_* files), and seven more import _vcvars from test_sat_pwm_override. OTGW_HOST_CXX does not reach them, and they print no [hostcc] line. Variants to keep: test_sat_tail_percentile has an asan argument, test_sat_ws_event_ring takes an extra directory argument. Move each to hostcc with its own flags.

Point 2, test_sat_published_curve fails under g++. Run in WSL Ubuntu with g++ 13.3, before and after TASK-3645: 'error: isfinite was not declared in this scope; did you mean std::isfinite' at t.cpp:41 of the generated file, Ran 0 tests, errors=1; MSVC passes it (Ran 5 OK). The generated C++ calls isfinite without std::, which MSVC accepts and g++ does not. Fix in the test's prelude (std::isfinite, or a using declaration), then run it on both compilers.

Order: point 2 first (one line, proves the method), then point 1 in batches, each batch run on MSVC and on g++ in WSL with the same test counts before and after. Light CPU, single files only while a build runs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 test_sat_published_curve compiles and passes under g++ (WSL) and MSVC with the same test count
- [ ] #2 The 21 test files with their own compiler loop call tests/hostcc.py; each has the same test count on MSVC and on g++ before and after
- [x] #3 The seven tests that import _vcvars from test_sat_pwm_override use hostcc instead
- [x] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. test_sat_published_curve under g++ (prelude only). 2. tests/hostcc.py gets optional std, includes, defines, extra sources and workdir, and a public pick that also prints the [hostcc] line; existing callers unchanged. 3. Convert per batch, each file keeps its own flags: a) SAT files, b) files that already have an MSVC path, c) files that had g++ only and now also compile with MSVC, d) tests/sat_loop_build.py alone, because about 14 SAT files import it. 4. A check in tests/test_hostcc.py that no other test file picks its own compiler: red on origin/dev, green at the end. Proof: per file the compiler command before and after (compared without compiling), then Ran, failed and skipped per compiler, origin/dev against this lane, on MSVC and on g++ in WSL. Tests only, no src. Found while counting: five more files with their own pick outside the search pattern of this task, and host_cxx_build in test/host/test_ot_reserved_range.py, a second shared pick; proposed to the coordinator as part of this task.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Scope decision (coordinator, 2026-12-22): five more test files with their own compiler pick (test_diyless_review_fixes, test_pic_boot_command_format, test_ps_summary_f88_overflow, test_settings_float_roundtrip, test_sat_autotune_removed) and host_cxx_build in test/host/test_ot_reserved_range.py are part of this task; host_cxx_build is one separate last commit that can be left out or reverted alone. Without them TASK-3645 AC2 is not true. The count is reported per file as total (ran + skipped) next to ran, failed and skipped per compiler; the total stays the same, ran may go up. A test that turns red with MSVC for the first time is reported, its expected value is not changed.

Commit 2: the SAT files with their own loop. Compared without compiling (compiler and program faked): the MSVC and the g++ command are the same as on origin/dev 9ff40aad4 for each file. test_sat_autotune_removed compiles nothing on current source, before and after.

Commit 3: files that already had an MSVC path. MSVC command the same. test_otd_master_line_stale_delay was MSVC only and now also compiles with g++; test_remote_telemetry_id_not_from_mac and test_remote_telemetry_identity_secret took MSVC first and now follow the shared order.

Commit 4: these nine had no MSVC path and were skipped on a Windows PC without g++. The g++ command is the same as before; the MSVC compile is new.

Commit 5: tests/sat_loop_build.py alone, because the whole-loop SAT files import it. The MSVC command is the same (checked with test_sat_loop_integration).

Commit 6, can be reverted alone: host_cxx_build uses the hostcc pick and returns the same (ok, output). test_local_recording_redaction and test_dhw_water_meter follow it. MSVC command the same for every other file that uses it; test_dhw_water_meter was not compared. test_hostcc without the real compile: Ran 12, OK. The check that no other test file picks its own compiler is red on origin/dev (28 files) and green here.

2026-12-22 09:20 sample of files, old (9ff40aad4) and new, MSVC and g++ 13.3 (WSL). Two files ran with MSVC for the first time and turned red; both causes were in the test setup, not in the firmware: test_pic_boot_command_format (3 failures: MSVC has no strlcpy, now a small one in the test prelude) and test_ps_summary_f88_overflow (2 failures: exit 0xC0000135, the address sanitizer DLL is only on the PATH of the vcvars shell; hostcc.compile_cpp now copies it next to the exe). No expected value was changed. After the fix: pic_boot 4 of 4 with both compilers (old MSVC run: 1 ran, 3 skipped), f88 2 of 2 (old MSVC: 0 ran, 2 skipped), sat_tail_percentile 9 of 9 (old MSVC: 8 ran, 1 skipped), remote_telemetry_lz 5 of 5 (old MSVC: 0 ran, 5 skipped), sat_power_energy 12 of 12 (same as old). New test in test_hostcc.py for the sanitizer: 14 of 14 OK, red without the DLL copy (3221225781).

2026-12-24, landing by otgw-dev-2 after beta.783. Robert, interactive, relayed by the coordinator at 01:48: "Ja, tests in 2.0.0 (Recommended)". The milestone stays 2.0.0. Tests only, no firmware source.

2026-12-24 03:34, MSVC pinned by hostcc, old (98274a528, dev) against new: test_sat_hcr_median_in_place 6 of 6 and 6 of 6; test_ot_timing_stable_route_3522 7 of 7 and 7 of 7; test_diyless_review_fixes 18 with 14 skipped and 18 with none skipped; test_remote_telemetry_duplicate_reply 10 with 8 skipped and 10 with none skipped. test_hostcc 14 of 14. test_ot_timing_stable_route_3522 was not in the list of this task; the guard in test_hostcc found it. test_sat_hcr_median_in_place had its own compiler check and now uses hostcc too.

2026-12-24, still open: the comparison of test counts with g++ for all files (AC2). A missing compiler still gives skipped tests; making that a failure is a separate commit.

2026-12-24 08:43: the work is on dev, merge 7b4a9826f. Before the push: push gate 7 commits 0 findings, evaluate.py --quick 112 passed and 0 failed on that commit, upload guard 2 OK. The 21 changed test files were green on 532e3e58b; that tree differs from the landed one only in one README line and the register pointer.

Still open: the count comparison between MSVC and g++ for all files (AC "The 21 test files with their own compiler loop"), the same for test_sat_published_curve, and the separate commit that turns a missing compiler into a failure. They wait until RC2 is on its way.

AC4: evaluate.py --quick 112 passed, 0 failed on 7b4a9826f, 2026-12-24, before the push of 08:43 (otgw-dev-2).

2026-12-25 otgw-docs, evidence opened and read back. #3: no file in tests, test or scripts imports _vcvars any more, and test_no_other_test_file_picks_its_own_compiler in tests/test_hostcc.py guards it. #1 and #2 stay open: the counts of MSVC and g++ have not been compared for all files.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.1.0, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".
<!-- SECTION:NOTES:END -->

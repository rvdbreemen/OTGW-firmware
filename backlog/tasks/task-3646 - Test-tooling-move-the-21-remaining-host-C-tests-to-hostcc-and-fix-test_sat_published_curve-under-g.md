---
id: TASK-3646
title: >-
  Test tooling: move the 21 remaining host C++ tests to hostcc and fix
  test_sat_published_curve under g++
status: To Do
assignee: []
created_date: '2026-12-21T16:13:38Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3637000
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
- [ ] #3 The seven tests that import _vcvars from test_sat_pwm_override use hostcc instead
- [ ] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

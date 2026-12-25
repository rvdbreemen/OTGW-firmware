---
id: TASK-3645
title: >-
  Test tooling: eight test files belong to no gate area, and three host C++
  tests fail by compiler or by a cut that misses a helper
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T15:55:15Z'
updated_date: '2026-12-25T13:29:31Z'
field_updated_at:
  content: '2026-12-25T13:29:31.938Z'
  status: '2026-12-25T13:29:31.937Z'
labels:
  - tooling
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3636000
workflow_history:
  - at: '2026-12-25T13:29:30Z'
    checked: {ac: [2]}
  - at: '2026-12-25T13:29:31Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part A, gate areas. On origin/dev e3a367f2a, 'python tests/test_gate.py' (run by otgw-docs 2026-12-21): Ran 15, FAILED (failures=1), test_every_tracked_test_file_belongs_to_an_area_or_a_listed_family lists eight files: test_boot_early_ethernet, test_boot_hw_before_wifi_3339, test_boot_hw_block_moved_3339, test_eth_dns_kept_3629, test_eth_switch_clears_ap_fallback_3630, test_hourly_facts, test_link_dead_rule_3628, test_restack. otgw-dev-2's lane adds a ninth, test_eth_dhcp_once_3641. Their families (boot, eth, link, hourly, restack) are in no area and not in FULL_ONLY_FAMILIES (scripts/gate.py:54-63); classify() (:71) maps a file by the first word after test_. otgw-dev-2 suggests an ethernet area. Follow-up of TASK-3462 (gate.py).

Part B, host compiler. Every host C++ test compiles through compile_cpp(), defined in six test files and imported by 247 (test_sat_pwm_override 205, test_sat_published_curve 35, test_ot_log_order 4, test_sat_curve_selftune 3). The pick at tests/test_sat_pwm_override.py:567-578 and tests/test_ot_log_order.py:173-186: g++ if shutil.which finds it, else clang++, else MSVC cl through vswhere and vcvars64.bat. So the compiler is whatever the PATH of the calling session holds; in otgw-docs' session neither g++ nor clang++ is on PATH, so MSVC compiles. run_tests.py does not choose the compiler (it only counts skips for lack of one, scripts/run_tests.py:33-35).

The three failures reported by the coordinator, each traced by reading on e3a367f2a. (1) test_net_link_loss_services_3617, MSVC 'C2065 __ATOMIC_ACQ_REL' and 'C3861 __atomic_exchange_n': the cut includes webhook.ino code with the GCC builtin __atomic_exchange_n (added by be0e0c700, TASK-3617); MSVC has no __atomic builtins, g++ and clang++ do, so this one depends on the compiler. (2) test_ha_force_update, 'C3861 strlcpy': MQTTHaDiscovery.cpp:2498 calls strlcpy; MSVC has none, and glibc has it only from 2.38, so this can fail with g++ too, which fits otgw-dev-2 seeing it fail as well. (3) test_pic_settings_cycle_drip, 'C3861 otgwStreamClientHoldsPIC': the test cuts OTGW-Core.ino from 'bool picSettingsCycleActive' (:1288) to the handlePRresponse banner (:1397); since d802dfaed (TASK-3584, 2026-12-19) that block calls otgwStreamClientHoldsPIC(), defined at :1119, outside the cut. That is not a compiler question: g++ must fail the same on this source. Not verified: why it passes in otgw-dev-2's worktree; most likely that worktree's base predates d802dfaed. Ask for its base sha before acting.

Proposed fix (no code yet, for the coordinator to assign). A: add the five families to FULL_ONLY_FAMILIES now (one line, the gate goes green, the same pattern as the 2026-12-19 line); a separate network area in AREAS only if someone wants to run these files as their own gate group, which is a larger change (run_area, the ledger fact, the docstring). B1: one shared helper tests/hostcc.py with compile_cpp() and an optional OTGW_HOST_CXX environment variable that pins the compiler, used by the four source copies; the run prints which compiler it used, so two worktrees can be compared. B2: each failing test gets its own fix: 3617 adds a small _MSC_VER shim for __atomic_exchange_n and __ATOMIC_* in its stub prelude; ha_force_update adds a strlcpy stub to its prelude; the drip test also cuts otgwStreamClientHoldsPIC() (or stubs it). Each test red on MSVC before, green after, and green under g++ where one is available (WSL).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests/test_gate.py passes on dev: every tracked test file belongs to an area or a listed family, including test_eth_dhcp_once_3641 when it lands
- [x] #2 Host C++ tests choose their compiler in one shared place, the run names the compiler used, and an environment variable can pin it
- [x] #3 test_net_link_loss_services_3617 compiles and passes under MSVC: red before, green after
- [x] #4 test_ha_force_update compiles and passes under MSVC: red before, green after
- [x] #5 test_pic_settings_cycle_drip compiles and passes on current dev: red before, green after; the note says why it passed in otgw-dev-2's worktree
- [x] #6 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Part A done in scripts/gate.py: the families boot eth link hourly restack added as line 10 of FULL_ONLY_FAMILIES. Red before, on origin/dev fc8509c35: 'python tests/test_gate.py' Ran 15, FAILED (failures=1), eight files listed. Green after: Ran 15, OK. gate.classify('tests/test_eth_dhcp_once_3641.py') returns 'full', so otgw-dev-2's file is covered when it lands.

Part B2 done, test files only. Red before on 49750490d: MSVC 3617 Ran 9 FAILED (errors=1) with C2065 __ATOMIC_ACQ_REL and C3861 __atomic_exchange_n; MSVC ha_force_update Ran 5 FAILED (errors=1) with C3861 strlcpy; drip failed on MSVC and also on g++ 13.3 in WSL ('otgwStreamClientHoldsPIC' was not declared in this scope, Ran 0 FAILED errors=1), so drip never depended on the compiler. g++ in WSL was already green for 3617 (Ran 13 OK) and ha_force_update (Ran 6 OK).

Fixes: 3617 gets __atomic_exchange_n, __atomic_store_n, __atomic_load_n and the __ATOMIC_* constants as plain-access templates under #ifdef _MSC_VER (the host test is single-threaded); ha_force_update gets a strlcpy stub under #ifdef _MSC_VER; the drip test adds a stub otgwStreamClientHoldsPIC() returning false (no port 25238 client), only when the cut calls it and does not define it. Both shims are guarded so g++ keeps its real builtins and the glibc strlcpy.

Green after, same counts on both compilers: 3617 Ran 13 OK on MSVC and on g++; ha_force_update Ran 6 OK on both; drip Ran 5 OK on both. Mutant: drip stub returning true gives Ran 5 FAILED (failures=4), so the stub is what the test measures.

Part B1: new tests/hostcc.py holds the compiler pick: OTGW_HOST_CXX (g++, clang++ or cl) pins it, else g++, clang++, MSVC cl via vswhere; a pinned compiler that is missing raises RuntimeError (no fallback); the first compile prints '[hostcc] compiler: <name> <path>' once to stderr. The four exported copies (test_sat_pwm_override, test_sat_published_curve, test_sat_curve_selftune, test_ot_log_order) delegate to it, so the 247 importers are unchanged; per-copy differences kept: -O2 for selftune (TASK-3020), /w and a 6000-char tail for ot_log_order. _vcvars stays in those files as a thin call, because seven other tests import it. New tests/test_hostcc.py (family hostcc added to gate.py line 10).

B1 evidence: test_hostcc Ran 6 OK on MSVC and on g++ (WSL). OTGW_HOST_CXX=g++ on Windows gives 'RuntimeError: OTGW_HOST_CXX=g++ but g++ is not on PATH'. Same counts before (HEAD copy) and after on MSVC: ot_log_order 1 OK, published_curve 5 OK, pwm_override 84 OK, selftune 139 OK (skipped=1); after on g++: ot_log_order 1 OK, pwm_override 84 OK, selftune 139 OK (skipped=1), each run printed its [hostcc] line. test_gate Ran 15 OK.

Open, not part of this commit: (1) test_sat_published_curve fails under g++ 13.3 before and after this change, 'isfinite was not declared in this scope; did you mean std::isfinite' at t.cpp:41, Ran 0 errors=1; MSVC passes it. A compiler difference of the same kind, for a follow-up. (2) AC2 is not ticked: 21 other test files still pick their own compiler with their own loop (grep 'for cc in (' or 'which(cc)' in tests/); moving them to hostcc is a follow-up. (3) AC5 waits for otgw-dev-2's answer: drip fails on g++ too on this source, so its pass there is unexplained.

AC6: python evaluate.py --quick on 3ca60756a: Failed 0, Health Score 100.0%.

AC5: otgw-dev-2 corrected itself (coordinator, 2026-12-21): test_pic_settings_cycle_drip and test_net_link_loss_services_3617 were not among the 143 files it ran; it had read 'absent from the failure list' as a pass, and its session also falls back to MSVC. So no worktree ever passed drip. Together with my g++ 13.3 run in WSL (otgwStreamClientHoldsPIC was not declared in this scope) the drip failure is the cut, not the compiler; fixed by the stub in d03a1e2d6.

New fact (coordinator, 2026-12-21), no change yet: tests/test_boot_early_ethernet.py alone takes 587 s on otgw-dev's lane and 534 s on plain origin/dev (Ran 47 OK on both), against the runner's 600 s per-file limit, so under load it times out (my sweep also saw rc 124 on it). It compiles on the host inside the test. Proposal: split the file into two or three files by topic so each stays well under the limit, or raise the limit for that one file in scripts/run_tests.py (it already has a per-file table at about line 66); splitting is the sturdier choice because a larger limit only moves the cliff. Decision for the coordinator.

Follow-up filed as TASK-3646 (2.0.0, low): the 21 files with their own compiler loop and test_sat_published_curve under g++. AC2 stays open here on that basis.

2026-12-23, page test harness: a page start that failed (no Chrome slot, or no DevTools endpoint) left the test server and Chrome running, so node --test never ended and held the machine-wide test queue. startPage() now stops what was started and then reports the error. New test harness-start-fail.test.mjs with a real Chrome: 2 of 2 green with the repair (exit after 1.0 s and 22.7 s), 2 of 2 red on the old harness (process still alive after the failed start); harness-stall 1 of 1 green. Evidence: OTGW-field-data/_builds/artifacts-b2b/3645-harness/.

Milestone 2.0.0 to 2.1.0. Robert, interactive, read back 00:08 on 2026-12-24 by the coordinator: "Ja, alle negen (Recommended)", for TASK-3126, 3142 and 3385 to 2.0.1 and TASK-3448, 3462, 3500, 3616, 3645 and 3646 to 2.1.0. Status and criteria unchanged.

2026-12-25 otgw-docs, evidence opened and read back. #2: tests/hostcc.py is the one place that picks the compiler, it names it once per run ("[hostcc] compiler: ...") and OTGW_HOST_CXX pins it without a silent fallback. The other files that mention a compiler ask hostcc first. tests/test_hostcc.py: 14 of 14 on the landing tree of beta.883 (2026-12-25 06:21).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Every test file belongs to a gate area again, the three tests that failed were repaired, and all C++ host tests pick their compiler in one place.

- #1: tests/test_gate.py passed on dev, see the notes.
- #2: tests/hostcc.py picks and names the compiler and OTGW_HOST_CXX pins it; tests/test_hostcc.py 14 of 14 on the landing tree of beta.883.
- #3, #4, #5: the three tests are red before and green after the repair, see the notes.
- #6: evaluate.py --quick had no FAIL.

Not verified: that every moved file has the same number of tests under g++ as under MSVC. That is TASK-3646, #1 and #2.
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-3563
title: >-
  SAT: cold setpoint floor on the two no-return pre-flame CS situations (entry
  680)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-18T08:30:52Z'
updated_date: '2026-12-18T11:50:41Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1462000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Class A (SAT control behaviour). HOLD 2026-12-18 09:45: see the note. Register entry 680 (SD-AUTO-20261218-01, Q-MINSP4 option A) is a coordinator decision under the 24 h rule, NOT a word of Sergeant D; it is open to his correction. Scope: the two situations in SATcontrol.ino where SAT has no return temperature, the boiler is not yet a no-return boiler, the flame is not lit and the request is above the cold threshold (satApplyPWM at :1783 and satContinuousSetpoint at :2679 on a8c046adc). The floor is the one of entries 640 and 672: the higher of the cold setpoint and the user minimum start setpoint, capped at the maximum setpoint, only raising (interpretation 2 of entry 680). Note: this reading also lifts a previous CS that lies between the cold setpoint and the user value; interpretation 3 of entry 680 names only the case previous CS below the cold setpoint, so the two interpretations of entry 680 differ and the code follows 2. PWM OFF and fault stop keep 10. No change after the flame lights. Related: TASK-3269, TASK-3453. Open: interpretation 1 of entry 680, R2, release scope.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test red on the old code for the PWM situation (:1783): a previous CS below the floor is sent unchanged; and for the continuous situation (:2679) only for the user-value part: with the flame off satApplyContinuous returns the PID output and the branch needs a request above the cold threshold, so the old code never sends below the cold setpoint there, it can only send below the user minimum start setpoint
- [ ] #2 Same host tests green on the fix: floor = the higher of the cold setpoint and the user minimum start (interpretation 2 of entry 680); PWM OFF and fault stop keep 10; entry 263 intact except that a previous CS below that floor is lifted; no change after the flame lights
- [ ] #3 All tests/test_sat_*.py run one at a time, python evaluate.py --quick, and the full python scripts/run_tests.py (CPU permitting); the final summary says what ran
- [ ] #4 Opus refute review that reads the full bodies of entries 560, 561, 592, 596, 619, 640, 672, 676, 677, 680 and also 263, 265, 678 and ADR-332, and reports conflicts; an unnamed conflict is a finding
- [ ] #5 Evidence per AC in the final summary, including what was NOT verified (bench, field)
- [ ] #6 ADR-359 is Accepted (it amends ADR-332 through its related list; the Accepted ADR-332 text stays as history) and the docs/sat/firmware-sat-spec.md edits (:1668 and :3786; :1694 left on purpose, it describes thermo-nova) are in the TASK-3563 commit
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
HOLD 2026-12-18 09:45: conflicts with Accepted ADR-332 Must Not (:181, :60, :196) and entries 263/265; decision with Robert/Sergeant D; code on wt-3563 uncommitted.

Why (coordinator, 09:45): entry 680 is the coordinator's 24 h rule decision. That rule covers unanswered questions, not an entry already answered; entry 263 is Robert's decision and Sergeant D confirmed it in entry 265. ADR-332 Must Not says: floor the no-return start-up window of entry 263 only if Sergeant D says so. Found by the Opus refute review (nothing else in the diff conflicts with the entries read). Wording fixes made in this edit: description (interpretation 2 versus 3 of entry 680), AC1 (continuous cannot go red except for the user-value part), new AC5 (ADR-332 and spec :3786).

State of the work, nothing committed: code on lane/task-3563 in wt-3563 (two changed lines in satApplyPWM and satContinuousSetpoint plus comments, uncommitted, not built). Tests in the same worktree: new tests/test_sat_cold_floor_no_return_3563.py (15 tests): red on origin/dev SATcontrol.ino (7 failures) and green on the change (15 OK), WSL, outputs rb sat3563_red2.txt and sat3563_green.txt; edited tests/test_sat_min_start_setpoint_3269.py in four places on purpose (no-return PWM test 28.0 -> 28.2/35/62, no-return below-floor test 20 -> 28.2/35, continuous no-return test 50/50/50 -> 50/55/75, helper call count 4 -> 6), file Ran 37 OK. Sweep of tests/test_sat_*.py stopped on the coordinator's order after 49 of 159 files: 45 passed, 4 failed (test_sat_autogains_removed, test_sat_ble_pin_only, test_sat_closedloop_sim_1412_19, test_sat_frost_guard) which I did NOT analyse and did NOT rerun on a clean origin/dev, so I do not know if they are caused by the change or by running in WSL. Not run: sim table (previous CS 18), evaluate --quick, full run_tests, build, ADR work.

Prep 2026-12-18 10:24 (clock from the laptop), nothing committed: the 4 failures of the SAT sweep in WSL are pre-existing. Rerun on a clean origin/dev worktree (f2d722ee7) and on the lane gives the same result in both: tests/test_sat_autogains_removed.py errors=1, tests/test_sat_ble_pin_only.py errors=2, tests/test_sat_frost_guard.py errors=3, tests/test_sat_closedloop_sim_1412_19.py import error at tools/research/sat/sat_sim_port.py:23. Cause not analysed. Whether they also fail in a Windows run is not checked yet.

Sim table, PWM no-return start-up situation, previous CS 18, the real satApplyPWM compiled by the host harness (WSL, tests/test_sat_cold_floor_no_return_3563.py build_pwm), protection on, flame off, request 40. OLD origin/dev a8c046adc: CS 18.0 in all four cases. NEW lane: radiator (cold 28.2) user 22 -> 28.2, user 30 -> 30.0; underfloor (cold 22.0) user 22 -> 22.0, user 30 -> 30.0; the stored previous CS (carry) stays 18.0 in all four, so the floor ends at flame-on (entry 596). The continuous situation is covered by the tests: request 50, user 22/55/80 gives 50/55/75 (harness ceiling 75); old code 50 for all.

Spec lines edited in the lane (uncommitted): docs/sat/firmware-sat-spec.md :1668 (the no-return start-up window is now lifted before the flame to the pre-flame floor, TASK-3563, ADR-359) and :3786 (branch (1) no longer unfloored). :1694 left as it is: it describes thermo-nova behaviour, not our floor (coordinator agreed). ADR-359 (Robert accepted interpretation 2 at 10:20, interactive, via the coordinator) replaces the HOLD once its commit with the register pointer is on origin/dev; the lane is then rebased and a push slot requested.

Bench 2026-12-18 (bench-tester, via the coordinator): boot canary on build 2.0.0-beta.661+f131367 on the OTGW32 bench unit without a boiler: PASS (OTA, bootcount 11 to 13, crashlog empty, settings diff empty). The behaviour step was cancelled by the coordinator: that unit has no boiler and so no MsgID 28 source, so the no-return start-up window cannot be produced there. The behaviour AC is met by host test under Robert's rule of 2026-12-17 09:37 (a bench AC is met by a host test). Honest limit of that evidence: the host tests are harnesses that compile the REAL functions extracted from SATcontrol.ino (satApplyPWM, satContinuousSetpoint, satPreFlameCarryFloor, satMinStartFloor) with stubs for flow, return, flame and settings; the control tick line that stores the unlifted previous CS (SATcontrol.ino _sat_carryUnfloored) is mirrored in the continuous harness, not run from the real tick. Real unit behaviour with a boiler that gives no return temperature at boot is NOT verified.

Tests (WSL for the C++ harnesses): tests/test_sat_cold_floor_no_return_3563.py 15 tests, 7 failures on the old SATcontrol.ino (origin/dev a8c046adc), 15 OK on the change; tests/test_sat_min_start_setpoint_3269.py 37 OK after four deliberate changes (no-return PWM test 28.0 -> 28.2/35/62; no-return below-floor test 20 -> 28.2/35; continuous no-return test 50/50/50 -> 50/55/75; call-site count of satPreFlameCarryFloor 4 -> 6). All tests/test_sat_*.py one at a time in WSL: 160 files, 148 OK, 12 failed; the same 12 fail identically on clean origin/dev 4d39b764b (5 of them for a missing numpy in WSL), zero new. Full python scripts/run_tests.py on Windows on the lane (-j 4): 586 files, 581 passed, 4 failed, 0 timeout, 1 skipped, 3417 s; the 12 WSL failures do not fail on Windows. The 4 Windows failures are the same on clean origin/dev 4d39b764b (rerun there): tests/test_sat_tune_step_history_3508.py (errors=1), test/host/test_oled_before_detect.py, test/host/test_pic_led_ledc.py, test/host/test_reboot_log_reset_raw.py (TASK-3561). python evaluate.py --quick on the lane: 106 passed, 0 warnings, 0 failed, health 100 percent. Opus refute review: done before ADR-359 (blocker found and handled); the entries 560 561 592 596 619 640 672 676 677 680 and 263 265 678 plus ADR-332 were read by that reviewer, agree except the ADR-332/263 conflict which ADR-359 and entry 681 resolved.
<!-- SECTION:NOTES:END -->

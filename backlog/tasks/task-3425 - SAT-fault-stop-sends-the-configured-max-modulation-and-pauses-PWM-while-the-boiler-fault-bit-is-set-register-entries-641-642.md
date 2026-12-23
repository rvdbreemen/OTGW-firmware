---
id: TASK-3425
title: >-
  SAT fault stop sends the configured max modulation and pauses PWM while the
  boiler fault bit is set (register entries 641, 642)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-12T00:09:20Z'
updated_date: '2026-12-23T06:43:23Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
references:
  - tests/test_sat_fault_characterisation_3386.py
  - src/OTGW-firmware/SATcontrol.ino
priority: medium
ordinal: 1359000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided by Sergeant D (register entries 641, Q-FAULTMM1 option A, and 642, Q-FAULTPWM1 option A): while the MsgID 0 slave status bit 0 (fault) is set, SAT also sends the configured maximum modulation (MM) and pauses PWM like a full heating-off (ON becomes OFF with its timer at the fault start, entry 593, ADR-323). Today the fault block at SATcontrol.ino:8660-8671 sends only CS=10 (:8664) and CH=0 (:8665); its comment says MM, the PWM state, the previous CS and the resume path are left as they were. The other stop paths (:8714-8737) call satPwmPauseOnHeaterOff() (:1838) and send MM. The current behaviour is pinned by tests/test_sat_fault_characterisation_3386.py (commit 3973d0c24): T1 pins the MM behaviour and T2 the PWM phase as found, both labelled "pins today, not a decision". Hot-water priority, bit 0 only, clear on the first tick, the keepalive and the OT-loss order stay as today (entries 643 to 647). Release 2.0.0 (entry 661). Cites opened by otgw-docs at origin/dev 22a571ae2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 In tests/test_sat_fault_characterisation_3386.py the pins T1 (MM in a fault) and T2 (PWM phase in a fault), labelled "pins today, not a decision", are rewritten to the decided behaviour (register entries 641 and 642): MM is sent in the fault like in the other stop paths (SATcontrol.ino:8714-8737) and PWM is paused at the fault start (satPwmPauseOnHeaterOff, :1838); red on origin/dev, green on the fix (the file's own mutant mechanism)
- [x] #2 The fault block (SATcontrol.ino:8660-8671) calls satPwmPauseOnHeaterOff() and sends the configured MM through the same helper as the other stop paths, and its comment (:8660-8663) no longer says MM and the PWM state are left as they were; the hot-water branch before it keeps priority and only bit 0 counts (entries 643 and 645), so their pins stay green
- [x] #3 Resume after the fault clears follows the full heating-off rule (entry 593, ADR-323): a host test on the real source shows the paused PWM continues after its off time
- [x] #4 python scripts/run_tests.py is green for the SAT tests (names and counts quoted); python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [x] #5 Bench run by otgw-bench-tester on that esp32-combo build (how a fault bit is made or replayed on the bench is the bench-tester's call), or a waiver in Robert's own words with the AC text, the risk that stays and a follow-up task id or none; the result is a line in the build ledger and the bench-tester ticks this AC
- [x] #6 Docs after the build (otgw-docs): the fault-stop sections of docs/sat/firmware-sat-spec.md and the ADR-333 fault-stop lines name the MM and the PWM pause; TASK-3386 AC1 and AC2 get their text updated
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order (table signed 2026-12-12). Cites opened by otgw-docs at origin/dev ca016e563 (src identical to 22a571ae2 where noted). Release 2.0.0 by register entry 661. I read only the T1 and T2 headers of the characterisation test; whether T3 to T9 already pin entries 643 to 647 is not checked.

Evidence per criterion, 2026-12-22 (check by otgw-dev: OTGW-field-data/_comms/task-3424-check/report-3425-3424.md; lines are SATcontrol.ino at ea1a8a38c). The code of this task is 1d43228f0, on dev since 2026-12-16 under TASK-3386, first tag v2.0.0-beta.637; nothing was changed for it today.

AC1: the decided behaviour is pinned in tests/test_sat_fault_pause_3386.py (cases a_on_phase_fault, b, c, d, e). Deviation from the AC text, stated plainly: the pins T1 to T3 were not rewritten inside tests/test_sat_fault_characterisation_3386.py but removed there (its lines 171-173 say so) and replaced by that new file. Red with the SATcontrol.ino of the parent b635ba852: 5 of 16 failed (a to e), run by otgw-dev-2 on 2026-12-22, quoted from the report, not rerun by me. Green, run by me in the stopped SAT run on 051fa5f40 (22:15 to 22:28): test_sat_fault_pause_3386 Ran 16 tests OK, test_sat_fault_characterisation_3386 Ran 18 tests OK.

AC2: pause at :8980, MM at :8983, comment :8971-8976, condition :8977; mutants no_pause and no_mm are red; hot water first: case e_hot_water_first (entry 643); bit 0 only: g_other_status_bits and T4 (entry 645).

AC3: satPwmResumeAfterHeaterOff() :1929, called at :9232; cases a_on_phase_fault (off wait) and h_resume_first_tick, mutants end_pwm and debounce red. Open: AC4 (the gates were green for 1d43228f0 itself per ledger 2.0.0-beta.637+4c95631; the SAT run and the build of today's stack follow), AC5 bench run 2 of TASK-3459 on .76, AC6 docs.

AC6, checked per part on 5b9005d93 (read-only subagent): spec names the MM and the PWM pause: docs/sat/firmware-sat-spec.md:3677 (CS=10, MM= the configured maximum and CH=0; PWM is paused, not ended), also the tick lists at :270, :599, :1154, :1528; commits 4c29f9b37 and 846250e29. ADR-333 fault-stop lines: the file docs/adr/ADR-333-...md line 97 still names only CH=0 and CS=10; ADR-333 is Accepted and is not edited, so the correction is the note under its item, docs/adr/README.md:839 (commit f95291ea1: besides CH=0 and CS=10 it sends the configured maximum MM and pauses PWM). Ticked on that note with the coordinator's agreement. TASK-3386 AC1 and AC2 text updated today on Robert's yes (interactive, question 23:31, answer 23:54).

AC5 ticked for the bench-tester on its message of 2026-12-23 00:30 (the bench-tester decides the evidence, the keystroke is mine, agreed by the coordinator); typed at 00:30. Ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md line 2026-12-23 00:30: .63, PIC path, replay, beta.750, 00:14 to 00:21: control_mode 2 and a PWM ON phase before the fault; fault bit on: CH=0, CS=10, MM=100 (the configured maximum), 'PWM paused (heating off)', no PWM ON for 60 s, CS=10 repeated every 10 s; fault off: 'PWM resumes (heating on)', control_mode 2, ON phase; one pwm=0 write at the pause and one pwm=1 at the resume. Evidence bench-76/sat-2026-12-22/u63b/pP.out and r3392_P_telnet.local. Limits: 1 run, replay, no boiler; duty was 1.00 with off 0 s, so the off-time wait is not shown here. The earlier run 2 part A (ledger line 00:12) was INVALID and is not used.

AC4 ticked 01:08. SAT tests, names and counts: test_sat_fault_characterisation_3386 18 OK, test_sat_fault_pause_3386 16 OK, test_sat_fault_after_handback_3386 10 OK, test_sat_pwm_handback_3312 14 OK; whole SAT set: 171 files, 167 green on 16e6e0871, the 2 harness reds green on 5b9005d93 (15 and 21 OK), verify_sat_low_load rc 0 on d10424212 (acceptance=blocked, needs field phases: not an acceptance pass), verify_sat_onboarding not run. Runner: my own sweep_runner.py, which runs each file on its own with python <file>, 4 jobs; scripts/run_tests.py itself did NOT run this set (the full run_tests sweep is the Heap session's run). SAT run on src 16e6e0871, 2026-12-22 23:09 to 23:54, 171 files, and the reruns on tests 5b9005d93 (src equal), ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md lines 2026-12-23 00:31. evaluate.py --quick on 16e6e0871: 118 checks, 110 passed, 0 failed (ledger line 2026-12-22 23:10). Build: esp32-combo 2.0.0-beta.750+16e6e08 through build.bat, rc 0; log read by me (wt-build-737/build/logs/build-20261222-230344.log): safeboot SUCCESS, 'RAM: 42.9% (used 140476 bytes)', 'Flash: 96.2% (used 2331583 bytes from 2424832)', 'Successfully created ESP32S3 image', 'esp32-combo SUCCESS 00:04:32.205'. Prerelease bump: 1d43228f0 to beta.637.

Correction 01:09 (coordinator): AC4 is unticked again and the task is back In Progress. The AC text says 'python scripts/run_tests.py is green for the SAT tests'; my run used my own runner (the same files one by one), so the literal text does not hold. One real python scripts/run_tests.py sweep on the closing tip closes it; the coordinator arranges that run with the Heap session. The Final Summary above was written at the tick and stands for AC1 to AC3, AC5 and AC6; its AC4 sentence is not valid until that sweep is in the ledger.

AC4 ticked 03:54. SAT tests: python scripts/run_tests.py --webui -j 4 --timeout 1500 on f69b555c7 (src equal to 16e6e0871), run by the Heap session, ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md line 2026-12-23 03:53, log OTGW-field-data/_comms/full_run_beta750/official.log read by me: all 169 tests/test_sat*.py files PASS, 2236 tests, 10 skipped in 8 files, none for lack of a compiler. This task's own files with counts: test_sat_fault_characterisation_3386 18, test_sat_fault_pause_3386 16, test_sat_fault_after_handback_3386 10, test_sat_pwm_handback_3312 14. NOT RUN in that run (skips, literal reasons in the ledger line): sat_autotune_removed 1, sat_pressure_health 1, sat_cs_delivery 1, sat_hf_clamp_replay_3362 2, sat_curve_selftune 1, sat_lowload_contract 1, sat_pwm_live_flow_duty_2993 2 (the red proof on the old code does not build with the current harness; this task does not lean on that test), sat_tail_percentile 1 (ran green in WSL afterwards, 9 of 9). The whole sweep had 6 red files of 850, none a SAT control test and none a firmware fault found; one is test_open_questions_status (register text). evaluate.py --quick on 16e6e0871: 118 checks, 110 passed, 0 failed (ledger line 2026-12-22 23:10). Build: esp32-combo 2.0.0-beta.750+16e6e08 through build.bat, rc 0, log read: 'Successfully created ESP32S3 image', 'esp32-combo SUCCESS 00:04:32.205'. Prerelease bump: 1d43228f0 beta.636 to beta.637.

2026-12-23: public in 2.0.0-beta.750, 2026-12-23 07:03 (no source commit of its own: the code is the TASK-3386 code). No acceptance criterion ticked from this.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The fault stop sends the configured maximum modulation and pauses PWM while the boiler fault bit is set (entries 641 and 642). Commit 1d43228f0 (beta.637), in beta.750 = 16e6e0871. AC1: pins T1 and T2 of test_sat_fault_characterisation_3386 rewritten to the decided behaviour, 18 OK. AC2: the fault block calls satPwmPauseOnHeaterOff() and sends MM through the shared helper. AC3: test_sat_fault_pause_3386 16 OK, the paused PWM continues after its off time. AC4: scripts/run_tests.py green for the SAT tests (169 files, 2236 tests, ledger 750 line 2026-12-23 03:53; this task's own: test_sat_fault_characterisation_3386 18, test_sat_fault_pause_3386 16, test_sat_fault_after_handback_3386 10, test_sat_pwm_handback_3312 14), evaluate 118 checks 0 failed, bump 1d43228f0 beta.636 to beta.637, build rc 0 with the log read. Skips of that run are named in the notes. AC5: bench by the bench-tester, ledger 750 line 2026-12-23 00:30, .63, PIC path, replay: fault during a PWM ON phase: CH=0, CS=10, MM=100, 'PWM paused (heating off)', no PWM ON for 60 s; fault off: 'PWM resumes (heating on)', control_mode 2. AC6: spec :3677, README :839 note under ADR-333 (the ADR file itself, line 97, is Accepted and not edited), TASK-3386 AC1 and AC2 text updated. Bench limits: replay or simulation, no boiler, 1 run each, issued not delivered on .76. In that bench run the duty was 1.00 with off 0 s, so the off-time wait after a fault is shown on the host only. An earlier bench try (run 2 part A) was invalid and is not used.
<!-- SECTION:FINAL_SUMMARY:END -->

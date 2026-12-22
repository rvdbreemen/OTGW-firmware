---
id: TASK-3425
title: >-
  SAT fault stop sends the configured max modulation and pauses PWM while the
  boiler fault bit is set (register entries 641, 642)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-12T00:09:20Z'
updated_date: '2026-12-22T23:30:43Z'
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
- [ ] #4 python scripts/run_tests.py is green for the SAT tests (names and counts quoted); python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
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
<!-- SECTION:NOTES:END -->

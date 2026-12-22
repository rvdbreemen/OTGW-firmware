---
id: TASK-3425
title: >-
  SAT fault stop sends the configured max modulation and pauses PWM while the
  boiler fault bit is set (register entries 641, 642)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-12T00:09:20Z'
updated_date: '2026-12-22T17:50:02Z'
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
- [ ] #1 In tests/test_sat_fault_characterisation_3386.py the pins T1 (MM in a fault) and T2 (PWM phase in a fault), labelled "pins today, not a decision", are rewritten to the decided behaviour (register entries 641 and 642): MM is sent in the fault like in the other stop paths (SATcontrol.ino:8714-8737) and PWM is paused at the fault start (satPwmPauseOnHeaterOff, :1838); red on origin/dev, green on the fix (the file's own mutant mechanism)
- [ ] #2 The fault block (SATcontrol.ino:8660-8671) calls satPwmPauseOnHeaterOff() and sends the configured MM through the same helper as the other stop paths, and its comment (:8660-8663) no longer says MM and the PWM state are left as they were; the hot-water branch before it keeps priority and only bit 0 counts (entries 643 and 645), so their pins stay green
- [ ] #3 Resume after the fault clears follows the full heating-off rule (entry 593, ADR-323): a host test on the real source shows the paused PWM continues after its off time
- [ ] #4 python scripts/run_tests.py is green for the SAT tests (names and counts quoted); python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [ ] #5 Bench run by otgw-bench-tester on that esp32-combo build (how a fault bit is made or replayed on the bench is the bench-tester's call), or a waiver in Robert's own words with the AC text, the risk that stays and a follow-up task id or none; the result is a line in the build ledger and the bench-tester ticks this AC
- [ ] #6 Docs after the build (otgw-docs): the fault-stop sections of docs/sat/firmware-sat-spec.md and the ADR-333 fault-stop lines name the MM and the PWM pause; TASK-3386 AC1 and AC2 get their text updated
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order (table signed 2026-12-12). Cites opened by otgw-docs at origin/dev ca016e563 (src identical to 22a571ae2 where noted). Release 2.0.0 by register entry 661. I read only the T1 and T2 headers of the characterisation test; whether T3 to T9 already pin entries 643 to 647 is not checked.
<!-- SECTION:NOTES:END -->

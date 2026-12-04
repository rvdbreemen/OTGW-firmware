---
id: TASK-3269
title: >-
  SAT minimum start setpoint: a user setting (default 22) that floors the CS
  only until the flame lights; PWM OFF keeps 10 (Sergeant D entries 561, 595,
  596)
status: To Do
assignee: []
created_date: '2026-12-04T21:48:00Z'
labels:
  - sat
milestone: 2.0.0
dependencies:
  - TASK-3180
ordinal: 1249000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D: entry 561 (Q-MINSP1a A: a user setting for the minimum value that starts heating, default 22, related to the CS we send), entry 595 (Q-MINSP1c A: the lowest setpoint at which the boiler starts, used to light the flame) and entry 596 (Q-MINSP1b A: it applies only until the flame lights; after that SAT sends its own value; in the PWM off phase we still send 10). Release 2.0.0 per Robert's DM 1578525017971630142 "A" (2026-12-04 21:34:51 UTC) as read by the coordinator; the entries still say 2.1.0, so wait for the register entry that records the scope. Today the setting does not exist (grep of src/OTGW-firmware at fdeda84ac). Overlap with entry 7: satPwmFlameOffHold (SATcontrol.ino:1270-1278) already floors the pre-flame CS at the cold setpoint (28.2 radiators, 22 underfloor), and heating runs only with the request above that cold setpoint, so at the default 22 the new floor changes nothing on any path; it acts only when a user enters a value above the cold setpoint. Whether the user value stacks with entry 7's floor as max(cold setpoint, user value) or replaces it (radiators would then drop from 28.2 to 22 at the default) is open (entries 561 (c), 596 Open): decided by the coordinator, BlueFlame asks Sergeant D if needed. Depends on TASK-3180 (both edit SATtypes.h, settingStuff.ino, restAPI.ino setting lists and data/v2.js).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Before coding: the coordinator's decision on (a) stack max(cold setpoint, user value) or replace entry 7's floor, (b) one value or per heating system, (c) range and step, (d) the trigger (proposed, our reading: satIsFlameOn(); the floor holds until the flame lights or a PWM OFF phase starts) is recorded in this task's notes, with the register entry if Sergeant D answers
- [ ] #2 Setting SATminstartsetpoint (float, default 22) in SATtypes.h, settingStuff.ino write/read, REST settings list, MQTT setting command and retained setting topic, settingsHelp.h, web UI (data/v2.js), status JSON
- [ ] #3 The floor is applied only on the pre-flame branches (!satIsFlameOn()), never inside satPwmFlameOffHold (it is called again after flame-on on the no-return path, SATcontrol.ino:1725 and satContinuousSetpoint): the PWM ON hold (:1715-1721), PWM ON without overshoot protection (:1714, prevCS), the continuous start hold (satContinuousSetpoint :2559-2565) and continuous without overshoot protection. The no-return window (entry 263: keeps the previous CS, :1720 and :2561), the TASK-1942 flood and a relight after a resumed pause (entry 593) are listed in the plan with their decision; a floor in the entry-263 window is a possible conflict and is not added without the coordinator's OK
- [ ] #4 Never lifted: the PWM OFF phase CS 10 (satApplyPWM :1708-1711, entry 596), the cold cutoff CS 10 (SATcontrol.ino:8988-8993, entry 12), hot water (:1705), SAT off and the frost guard (entries 460, 461)
- [ ] #5 Host tests on the real control code, red on origin/dev and green on the fix, with a user value above the cold setpoint (e.g. 35 on radiators; at the default 22 the old and new code agree): (1) PWM ON before flame-on: CS >= 35; (2) after satIsFlameOn() the CS is SAT's own value again (mutant: floor kept after flame-on goes red); (3) PWM OFF phase: CS 10; (4) cold cutoff: CS 10; (5) default 22 on radiators and underfloor: CS identical to origin/dev on every path (no behaviour change for users who set nothing)
- [ ] #6 ADR: an amending ADR of ADR-199 (Accepted, cold state and CH-enable rule), Proposed, as entry 561's own task line names; README note on ADR-199; adr relate. Docs: firmware-sat-spec.md, manual en/nl, MQTT.md, REST docs
- [ ] #7 python scripts/run_tests.py green, evaluate.py --quick no new FAIL, esp32-combo build; bench by otgw-bench-tester on a unit with the user value above the cold setpoint: CS at the ON start equals the floor until the flame-on edge, then SAT's own CS; PWM OFF phase CS 10; narration shows the floor
<!-- AC:END -->

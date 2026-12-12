---
id: TASK-3269
title: >-
  SAT minimum start setpoint: a user setting (default 22) that floors the CS
  only until the flame lights; PWM OFF keeps 10 (Sergeant D entries 561, 595,
  596)
status: In Progress
assignee:
  - sat-minstart
created_date: '2026-12-04T21:48:00Z'
updated_date: '2026-12-12T00:39:01Z'
labels:
  - sat
milestone: 2.0.0
dependencies:
  - TASK-3180
ordinal: 1249000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D: entry 561 (Q-MINSP1a A: a user setting for the minimum value that starts heating, default 22, related to the CS we send), entry 595 (Q-MINSP1c A: the lowest setpoint at which the boiler starts, used to light the flame) and entry 596 (Q-MINSP1b A: it applies only until the flame lights; after that SAT sends its own value; in the PWM off phase we still send 10). Release 2.0.0: register entry 600 (Robert, "I want these changes in the 2.0.0 firmware", 1578524314670604460, and "A", DM 1578525017971630142); entry 561's setting falls into 2.0.0 with it. Today the setting does not exist (grep of src/OTGW-firmware at fdeda84ac). Overlap with entry 7: satPwmFlameOffHold (SATcontrol.ino:1270-1278) already floors the pre-flame CS at the cold setpoint (28.2 radiators, 22 underfloor), and heating runs only with the request above that cold setpoint, so at the default 22 the new floor changes nothing on any path; it acts only when a user enters a value above the cold setpoint. Blocked: on TASK-3180 (same files) and on Sergeant D's answer to the stack question (AC8); not implemented before that answer, because it changes SAT control.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Setting SATminstartsetpoint (float, default 22) in SATtypes.h, settingStuff.ino write/read, REST settings list, MQTT setting command and retained setting topic, settingsHelp.h, web UI (data/v2.js), status JSON
- [ ] #2 The floor is applied only on the pre-flame branches (!satIsFlameOn()), never inside satPwmFlameOffHold (it is called again after flame-on on the no-return path, SATcontrol.ino:1725 and satContinuousSetpoint): the PWM ON hold (:1715-1721), PWM ON without overshoot protection (:1714, prevCS), the continuous start hold (satContinuousSetpoint :2559-2565) and continuous without overshoot protection. The no-return window (entry 263: keeps the previous CS, :1720 and :2561), the TASK-1942 flood and a relight after a resumed pause (entry 593) are listed in the plan with their decision; a floor in the entry-263 window is a possible conflict and is not added without the coordinator's OK
- [ ] #3 Never lifted: the PWM OFF phase CS 10 (satApplyPWM :1708-1711, entry 596), the cold cutoff CS 10 (SATcontrol.ino:8988-8993, entry 12), hot water (:1705), SAT off and the frost guard (entries 460, 461)
- [ ] #4 Host tests on the real control code, red on origin/dev and green on the fix, with a user value above the cold setpoint (e.g. 35 on radiators; at the default 22 the old and new code agree): (1) PWM ON before flame-on: CS >= 35; (2) after satIsFlameOn() the CS is SAT's own value again (mutant: floor kept after flame-on goes red); (3) PWM OFF phase: CS 10; (4) cold cutoff: CS 10; (5) default 22 on radiators and underfloor: CS identical to origin/dev on every path (no behaviour change for users who set nothing)
- [ ] #5 ADR: an amending ADR of ADR-199 (Accepted, cold state and CH-enable rule), Proposed, as entry 561's own task line names; README note on ADR-199; adr relate. Docs: firmware-sat-spec.md, manual en/nl, MQTT.md, REST docs
- [ ] #6 python scripts/run_tests.py green, evaluate.py --quick no new FAIL, esp32-combo build; bench by otgw-bench-tester on a unit with the user value above the cold setpoint: CS at the ON start equals the floor until the flame-on edge, then SAT's own CS; PWM OFF phase CS 10; narration shows the floor
- [ ] #7 Design (coordinator 2026-12-04 23:03): ONE value for all heating systems. Range: SAT_MIN_SETPOINT 10 (SATcontrol.ino:140) to SAT_MAXTSET_MAX 80 (SATtypes.h:541), the bounds of the max flow setpoint setting (settingStuff.ino:930); at run time the CS keeps the existing ceiling satEffectiveMaxSetpoint (SATcontrol.ino:425). Step 0.1, the CS resolution (satQuantizeTenths in satSendCS, SATcontrol.ino:700). Trigger: satIsFlameOn() (our reading of entry 596's "until the flame lights"). The no-return window of entry 263 gets no floor until Sergeant D says otherwise
- [ ] #8 Stack rule (Sergeant D's decision, Q-MINSP2a option A, register entry 640; first written as our reading by the coordinator 23:03): the pre-flame floor is max(cold setpoint, user value), so entry 7's floor stays and the default 22 changes nothing for anyone. No question is left for him; the code follows entry 640
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 23:0x otgw-architect: scope confirmed by register entry 600 at 80e9571 (opened). Coordinator 23:03 decisions written into AC7 (one value, range 10 to 80 from existing limits, step 0.1, trigger satIsFlameOn(), no floor in the entry-263 window) and AC8 (stack as our reading, waits for Sergeant D). Amending ADR of ADR-199 stays Proposed (AC5).

2026-12-07 otgw-architect: ADR-332 written as Proposed via adr-kit (amends ADR-199; adr relate with ADR-199, ADR-305, ADR-311; README note on ADR-199). Encodes AC2/AC3/AC7 and the AC8 stack rule as Open Question 1 (max vs replace, Sergeant D) plus OQ2 (does the floor apply to the entry-348 return+18 hold). Not accepted; acceptance after OQ1 answer, host tests and Robert's yes. AC5 docs part (spec, manual, MQTT, REST) stays with the implementer.

lane sat-minstart started 2026-12-11, worktree wt-sat-minstart

2026-12-11 otgw-docs, on the coordinator's order. Robert's DM answer 'A' (verbatim, DM channel 1570160296146899116, reply id 1580815474344722605, to DM 1580735926638743625), relayed by the coordinator and recorded as register entry 634 with its interpretation: keep SATminstartsetpoint in 2.0.0; Sergeant D's open question first; this task starts after his answer; ADR-332 is accepted after the host tests (the DM advice was B, 2.1.0; he chose A). Correction of the DM text, checked in the register: OQ2 is Q-MINSP2b, answered A by Sergeant D (entry 619); OQ1 is Q-MINSP2a, his words without an option letter in entry 618 (not recorded as A), the re-ask (message id 1580510892246835294, as relayed) is unanswered. So ONE question gates this task: Q-MINSP2a, and it is a stable gate. ADR-332 is Proposed; the architect does the four gates with signer Robert; nothing is Accepted by otgw-docs. No code claim; no AC ticked.

ACs: 2026-12-12 otgw-docs, on the coordinator's order: AC8 updated, the stack rule is Sergeant D's decision (register entry 640), not our reading. No AC ticked, no other AC changed.
<!-- SECTION:NOTES:END -->

---
id: TASK-3602
title: >-
  GH 709 follow-up: SAT setpoint not delivered with a thermostat that sends
  MsgID 1 only during its own demand, choose the remedy
status: To Do
assignee: []
created_date: '2026-12-19T21:31:36Z'
updated_date: '2026-12-19T21:57:11Z'
labels:
  - sat pic gh-709
dependencies:
  - TASK-3601
priority: high
ordinal: 3599000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of GH 709 (https://github.com/rvdbreemen/OTGW-firmware/issues/709). Finding 2026-12-19: on a PIC board SAT CS reaches the boiler only inside a MsgID 1 write the thermostat sends (gateway.asm:2799-2811); the reporter thermostat sends MsgID 1 only during its own heat demand, so in most PWM ON phases the boiler got CH enable but no SAT setpoint and followed its own target. The earlier ratchet explanation (CS = flow - 1 driving flow up) is unproven for that unit. Possible follow-up, ordered by impact (low to high): 1 detection and warning (TASK-3601); 2 thermostat brand and model from the reporter (asked on 709 2026-12-19); 3 user instruction: push setpoint off and thermostat setpoint well above the room, so the thermostat keeps sending MsgID 1; 4 automatic keep-alive push: TC= a little above the SAT target while detection fires, TC=0 on release (SAT behaviour, Sergeant D); 5 SAT degraded CH-only mode while detection fires (SAT behaviour, Sergeant D); 6 thermostat off the OT bus, PIC as master (gateway.asm:1824-1839), room temperature from another source; 7 PIC slots UI=16 plus AA=1 (TASK-3600, highest impact, opt-in only). After that, the ratchet simulation (MODEL RESULT, boiler calibrated on the window where MsgID 1 did arrive) only for systems where CS arrives.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The reporter thermostat brand and model and its OpenTherm settings are recorded in the notes, or the question is closed as unanswered after 14 days
- [ ] #2 One remedy from options 3 to 7 is chosen by Robert, and for options 4 and 5 by Sergeant D, with the decision and its source in the notes
- [ ] #3 A follow-up implementation task exists for the chosen remedy, or the notes say why none is needed
- [ ] #4 The 709 issue gets a reply with the outcome, without remote telemetry numbers
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Findings moved from TASK-3600 (archived 2026-12-19 22:56 on Robert's remark that a solution task before a choice is premature). PIC 6.8: MsgID 1 is substituted only in a thermostat MsgID 1 write (gateway.asm:2799-2811); sent as an alternative it always becomes a WRITE with the user CS (:2807-2809, :2812, :2822-2828); alternatives go only into slots of Data-IDs 0..127 that the boiler rejected 3 times or that UI= marks unknown (:2399-2418, :3519-3538), IDs 128+ never (:3526-3527); default list 116..123 (:5521). Slot budget: CS=, CH=, MM=, PR= use no free slot; PM= (before alternatives, :3464-3470) and rare SH=/SW=/TP= do. Risks of option 7 (UI=16 plus AA=1): thermostat gets Unknown-DataID on MsgID 16 (OTGW-Protocol.md:206); unknown how long a boiler holds Tset between MsgID 1 frames; UI/AA/DeleteAlt change PIC EEPROM persistently; Tset 0 in the alternative slot after SAT releases (:2822-2828). Robert: option 7 is NOT the least-impact option.
<!-- SECTION:NOTES:END -->

---
id: TASK-3602
title: >-
  GH 709 follow-up: SAT setpoint not delivered with a thermostat that sends
  MsgID 1 only during its own demand, choose the remedy
status: Done
assignee: []
created_date: '2026-12-19T21:31:36Z'
updated_date: '2026-12-30T12:52:00Z'
labels:
  - sat pic gh-709
milestone: m-4
dependencies:
  - TASK-3601
priority: high
ordinal: 3599000
field_updated_at:
  content: '2026-12-29T21:37:50.398Z'
  status: '2026-12-29T21:37:50.397Z'
workflow_history:
  - at: '2026-12-24T09:23:35Z'
    checked: {ac: [1]}
  - at: '2026-12-29T21:37:50Z'
    from: To Do
    status: Done
    checked: {ac: [2, 3, 4]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of GH 709 (https://github.com/rvdbreemen/OTGW-firmware/issues/709). Finding 2026-12-19: on a PIC board SAT CS reaches the boiler only inside a MsgID 1 write the thermostat sends (gateway.asm:2799-2811); the reporter thermostat sends MsgID 1 only during its own heat demand, so in most PWM ON phases the boiler got CH enable but no SAT setpoint and followed its own target. The earlier ratchet explanation (CS = flow - 1 driving flow up) is unproven for that unit. Possible follow-up, ordered by impact (low to high): 1 detection and warning (TASK-3601); 2 thermostat brand and model from the reporter (asked on 709 2026-12-19); 3 user instruction: push setpoint off and thermostat setpoint well above the room, so the thermostat keeps sending MsgID 1; 4 automatic keep-alive push: TC= a little above the SAT target while detection fires, TC=0 on release (SAT behaviour, Sergeant D); 5 SAT degraded CH-only mode while detection fires (SAT behaviour, Sergeant D); 6 thermostat off the OT bus, PIC as master (gateway.asm:1824-1839), room temperature from another source; 7 PIC slots UI=16 plus AA=1 (TASK-3600, highest impact, opt-in only). After that, the ratchet simulation (MODEL RESULT, boiler calibrated on the window where MsgID 1 did arrive) only for systems where CS arrives.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The reporter thermostat brand and model and its OpenTherm settings are recorded in the notes, or the question is closed as unanswered after 14 days
- [x] #2 One remedy from options 3 to 7 is chosen by Robert, and for options 4 and 5 by Sergeant D, with the decision and its source in the notes
- [x] #3 A follow-up implementation task exists for the chosen remedy, or the notes say why none is needed
- [x] #4 The 709 issue gets a reply with the outcome, without remote telemetry numbers
- [ ] #5 Before option A is built: recordings show that a boiler with CH=0 stays off when the setpoint is above 10; the notes name the recordings, how many boilers and how long. When a boiler does not stay off, the question goes back to Sergeant D
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Findings moved from TASK-3600 (archived 2026-12-19 22:56 on Robert's remark that a solution task before a choice is premature). PIC 6.8: MsgID 1 is substituted only in a thermostat MsgID 1 write (gateway.asm:2799-2811); sent as an alternative it always becomes a WRITE with the user CS (:2807-2809, :2812, :2822-2828); alternatives go only into slots of Data-IDs 0..127 that the boiler rejected 3 times or that UI= marks unknown (:2399-2418, :3519-3538), IDs 128+ never (:3526-3527); default list 116..123 (:5521). Slot budget: CS=, CH=, MM=, PR= use no free slot; PM= (before alternatives, :3464-3470) and rare SH=/SW=/TP= do. Risks of option 7 (UI=16 plus AA=1): thermostat gets Unknown-DataID on MsgID 16 (OTGW-Protocol.md:206); unknown how long a boiler holds Tset between MsgID 1 frames; UI/AA/DeleteAlt change PIC EEPROM persistently; Tset 0 in the alternative slot after SAT releases (:2822-2828). Robert: option 7 is NOT the least-impact option.

2026-12-22 (otgw-architect, coordinator order; description and ACs unchanged). Two statements in the description are wrong for this unit, see the analysis in TASK-3221. (1) 'the reporter thermostat sends MsgID 1 only during its own heat demand': it stops sending for minutes to hours while it still asks for heat; each stop has the same signature (last value exactly 80.00, CH bit off, then heat requests with the CH bit only), which looks like a switch to on/off control (reading, not confirmed). (2) 'followed its own target': the boiler keeps the last value it received. Remedies 3 and 4 (keep the thermostat asking for heat, so that it keeps sending) rest on statement 1 and are not supported by this data. Remedy 5 (CH-only mode) has to deal with the held value: SAT's off value of 10 can be the last one, and then CH=1 gives almost no heat.

Proposed new sentences for the description: 'The reporter's thermostat stops sending MsgID 1 for long periods, also while it asks for heat; the cause is not known. In such a period the boiler gets CH enable but no SAT setpoint, and it keeps the last setpoint it received.' For AC1: thermostat Intergas Comfort Touch (named by the reporter 2026-12-20), boiler Intergas Kombi Kompakt HReco 36 (2026-12-03); the thermostat's OpenTherm settings are still unknown and are asked in the draft reply for the issue. For the open point 'unknown how long a boiler holds Tset': this boiler held it for more than two hours; other boilers are not measured. The remedies touch SAT behaviour and go to Sergeant D when this task is picked up.

AC1 (otgw-docs, 2026-12-24): thermostat Intergas Comfort Touch, boiler Intergas Kombi Kompakt HReco 36. The reporter found no setting for OpenTherm, modulating or on/off control in the menu or the manual of the thermostat. The boiler has a parameter "E." (how it reacts to OpenTherm and the room thermostat) that is on 3, load control. Source: comments of the reporter of 2026-12-20 and 2026-12-22 19:33 UTC, https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-7964811048 . We have not tested what the other values of "E." do together with SAT.

Robert, interactive in the coordinator session, 2026-12-25 about 08:00: "Terugvalstand in SAT" (a fall-back in SAT). About 08:02, on the time: "Ontwerp nu, bouwen 2.0.1 (Recommended)". Sergeant D decides the behaviour, so criterion 2 stays open until that decision is in these notes.

Sergeant D chose A for release 2.0.1, 2026-12-26, 08:22 local (register entry 708, local, not pushed yet). A: SAT keeps control and heats with CH on and off; on a gateway where the setpoint did not reach the boiler before, the PWM pause sends CH=0 with the calculated setpoint, not CS=10; the stop at a boiler fault stays CS=10 and CH=0. #2 stays open: it also needs the choice of Robert.

#5 is the check that the question to Sergeant D promised. It is not done yet.

2026-12-29 2.0.1 triage: GitHub issue #709 (https://github.com/rvdbreemen/OTGW-firmware/issues/709, SAT control setpoint stays at 72.6 C while SAT sends lower values; field data). Milestone 2.0.1 (already set), priority high.

2026-12-29 kept in 2.0.1 for now: investigate; fix if small, else move at triage (Robert 2026-12-29: 2.0.1 is a small, fast minor release).

2026-12-29 otgw-docs: moved out of 2.0.1 to 2.0.2 (moved out of 2.0.1 to keep it a minor, Robert 2026-12-29). Investigated 2026-12-29 by otgw-dev-4: no code change; the remedy is blocked on Robert's explicit option-A choice (AC2) and the AC5 field recordings (a boiler with CH=0 stays off when the setpoint is above 10 C) before the SAT PWM pause change can be built; not small/safe for release day. Task stays open (To Do).

2026-12-29 otgw-dev-4 facts: TASK-3601 warning shipped (bCsNotDelivered status/publish; SATcontrol.ino:2807 and :6121; SATtypes.h:498). Sergeant D option A (entry 708, 2026-12-26): on a PWM pause send CH=0 with the calculated setpoint, not CS=10, and only where the setpoint did not reach the boiler. TASK-3602 AC2 is still open (Robert's option choice) and AC5 needs the recordings.

2026-12-29 otgw-docs: AC2 ticked. Robert's decision (DM 2026-12-29 ~23:20 CET), verbatim: "1. A  2. waiver: dit is het risico dat we bij Interagas accepteren." Remedy A chosen by Robert; Sergeant D chose A for release 2.0.1 on 2026-12-26 08:22 local (register entry 708). A = SAT keeps control and heats with CH on and off; on a PIC gateway where the setpoint did not reach the boiler (MsgID 1 missing), a SAT PWM pause sends CH=0 with the calculated setpoint instead of CS=10; the boiler-fault stop stays CS=10/CH=0.

2026-12-29 otgw-docs: AC3 ticked. Follow-up implementation task is TASK-3945 (milestone 2.0.2, priority high, labels sat,pic): SAT option A for GH #709 (PWM pause CH=0 with calculated setpoint when not delivered; boiler-fault stop stays CS=10/CH=0; tests red/green; bench on an Original OTGW with a thermostat that stops MsgID 1; ADR/register note if needed). Robert confirmed TASK-3602 and TASK-3945 both stay in 2.0.2 (2026-12-29).

2026-12-29 otgw-docs: AC4 ticked. BlueFlame posted the GH #709 reply: comment id 8200632403, 2026-12-29T21:35:41Z, https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-8200632403 - thanks JacobLotz, v2.0.0 has the bCsNotDelivered warning, the chosen fix A goes to the next minor release (PWM pause sends CH=0 with the calculated setpoint instead of CS=10 when the thermostat stopped sending MsgID 1 and the setpoint did not reach the boiler; boiler fault stop unchanged), not in 2.0.0, no dates/telemetry numbers.

2026-12-29 otgw-docs: AC5 WAIVED by Robert (DM 2026-12-29 ~23:20 CET), exact words: "waiver: dit is het risico dat we bij Interagas accepteren." AC text: "Before option A is built: recordings show that a boiler with CH=0 stays off when the setpoint is above 10; the notes name the recordings, how many boilers and how long. When a boiler does not stay off, the question goes back to Sergeant D". Risk: a boiler with CH=0 above 10 C may ignite; accepted by Robert for the Intergas Kombi Kompakt HReco 36 case. Follow-up: none (no field-check task; TASK-3945 implements option A with the accepted risk).

2026-12-30 otgw-docs: Robert broadened the AC5 waiver (DM 1587814112795299861, a reply to the coordinator's question 1587810541932515421), verbatim: "1. ja, breder." The 2026-12-29 waiver ("waiver: dit is het risico dat we bij Interagas accepteren.") applies broadly: every PIC gateway where MsgID 1 was ever missing for 120 s while SAT had CH=1. The risk accepted is the same: a boiler with CH=0 above 10 C may ignite.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29. AC1 thermostat and boiler recorded (Intergas Comfort Touch, Intergas Kombi Kompakt HReco 36; TASK-3221). AC2 remedy A chosen by Robert (DM ~23:20: "1. A") and Sergeant D entry 708. AC3 follow-up TASK-3945 in 2.0.2 (high, sat,pic). AC4 GH #709 reply by BlueFlame, comment 8200632403 (2026-12-29T21:35:41Z). AC5 WAIVED by Robert ("waiver: dit is het risico dat we bij Interagas accepteren."; risk: boiler with CH=0 above 10 C may ignite; accepted for the Intergas Kombi Kompakt HReco 36; follow-up none).

2026-12-30: the AC5 waiver is broadened by Robert (DM 1587814112795299861: "1. ja, breder."): it applies to every PIC gateway where MsgID 1 was ever missing for 120 s while SAT had CH=1, not only the Intergas Kombi Kompakt HReco 36 case.
<!-- SECTION:FINAL_SUMMARY:END -->

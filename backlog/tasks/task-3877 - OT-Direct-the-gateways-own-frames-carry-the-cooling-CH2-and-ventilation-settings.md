---
id: TASK-3877
title: >-
  OT-Direct: the gateway's own frames carry the cooling, CH2 and ventilation
  settings
status: In Progress
assignee: []
created_date: '2026-12-25T23:01:30Z'
updated_date: '2026-12-26T15:12:33Z'
field_updated_at:
  content: '2026-12-26T14:21:11.747Z'
  status: '2026-12-26T15:12:33.682Z'
labels:
  - opentherm
  - otdirect
  - bug
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/audit_opentherm_2026-12-25.md
  - OTGW-field-data/_comms/opentherm-rc3-indeling_2026-12-25.md
priority: high
ordinal: 3833000
workflow_history:
  - at: '2026-12-25T23:01:34Z'
    status: To Do
  - at: '2026-12-26T15:12:33Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
In its own status frame (MsgID 0, sent in master mode, and in gateway mode without a thermostat) the gateway leaves "cooling enable" off after `CL=50` and "CH2 enable" off after `C2=40`, unless CE=1 or H2=1 was sent too. In a thermostat's status frame that passes through, both bits are set (TASK-1833, ADR-229). The PIC has one rule for both (readstatus, gateway.asm 6.6 :2712-2742).
The ventilation settings (vent enable, open bypass, automatic bypass, free ventilation) never leave the gateway: the read of MsgID 70 always carries 0. The bit numbers in the comments of OTDirecttypes.h are wrong too: OpenTherm v4.2 section 6.4 has bit 0 ventilation, bit 1 bypass open, bit 2 bypass automatic, bit 3 free ventilation.
The gateway also reads MsgID 101 with 0, which means "solar completely switched off" (section 6.7).

Robert, interactive in the coordinator session, 2026-12-25 23:48, on the question which findings of the OpenTherm audit go into RC3: "Hele voorstel". This task holds A4 and A5 of the audit. The text is by otgw-architect, who read the code on origin/dev 3da46a86e. Nothing has been run yet: the defects are found by reading, so criterion #1 is the proof that the defect exists.

Notes:
- Consequence of #5: without a thermostat that asks for it, the solar storage status is no longer shown. Showing it needs a setting for the solar mode; that is a new wish, not part of this task.
- There is no ventilation unit on the bench: the effect in a real unit stays unproven and is said so in the release notes.
- otgw-architect writes the addition to ADR-229 (the rule now also holds for the own frame) for the same landing.

Definition of done, next to the project default:
- The new or changed tests fail on the code before the fix and pass on the fix; both results are in the notes with the commit hash.
- All test files that cut code from the changed files are green, `python evaluate.py --quick` shows no new FAIL.
- Image size and static RAM before and after are in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real frame builder, first red on the old code: `CL=50` sets bit 2 of the gateway's own MsgID 0, `CL=50` with `CE=0` does not; `C2=40` sets bit 4, `C2=40` with `H2=0` does not.
- [ ] #2 The own frame and the passing frame use one function for these bits. With no command in force the own frame is identical to that of the old code, in master mode and in gateway mode without a thermostat. `CE=1` or `H2=1` alone keeps setting its bit in the own frame, as today.
- [ ] #3 Host test, first red on the old code: each of the four ventilation settings alone sets exactly its own bit (0, 1, 2, 3) in the gateway's read of MsgID 70, from the schedule and from an alternative slot. All four off gives the same frame as before.
- [ ] #4 A thermostat's own MsgID 70 passes unchanged.
- [ ] #5 The gateway no longer sends a read of MsgID 101 of its own accord. The answer to a thermostat's MsgID 101 is still published.
- [ ] #6 The help texts of the four settings say what happens, including that they do not change a MsgID 70 frame of the thermostat itself. The bit numbers in OTDirecttypes.h are right.
- [ ] #7 The settings "Open ventilation bypass now" and "Ventilation bypass: automatic" are shown again on the settings page of a gateway with OT-Direct, in every language of the page. Page test, first red on the old page.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
#7 added. Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator: "Zichtbaar maken (Aanbevolen)". The question named what follows: a ventilation setting that was already on sends a real command after the update, and the gateway no longer asks for MsgID 101 by itself. Say both in the release notes.

For #7: the page hides the rows otdopenbypass and otdautobypass with SET_HIDE_ROW (v2.js:5494 on cdf01c505). TASK-3121 did that because nothing in the firmware read them. The third row there, otdhasbypassrelay, is another setting and is not part of this answer.

Robert, typed in the coordinator session, 2026-12-26 15:18: "Pak 3868,3869,3741 en 3742 plus 3767, 3754 en 3769. 1. Ja, de echte fouten moeten er opgelost worden, dus pak ze. En het geheugen ook. Zorg dan dat ze in RC3 meekomen." "1." answers the coordinator's question about TASK-3877 and TASK-3878, as passed on by the coordinator (15:21): both go into RC3.
<!-- SECTION:NOTES:END -->

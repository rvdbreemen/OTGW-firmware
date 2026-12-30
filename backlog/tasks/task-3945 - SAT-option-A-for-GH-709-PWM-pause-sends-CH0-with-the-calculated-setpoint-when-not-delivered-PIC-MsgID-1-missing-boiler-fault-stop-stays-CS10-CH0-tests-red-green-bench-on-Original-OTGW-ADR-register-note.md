---
id: TASK-3945
title: >-
  SAT option A for GH #709: PWM pause sends CH=0 with the calculated setpoint
  when not delivered (PIC, MsgID 1 missing); boiler-fault stop stays CS=10/CH=0;
  tests red/green; bench on Original OTGW; ADR/register note
status: To Do
assignee: []
created_date: '2026-12-29T21:37:12Z'
updated_date: '2026-12-30T19:04:00Z'
labels:
  - sat
  - pic
milestone: m-4
dependencies: []
priority: high
type: bug
ordinal: 3898000
workflow_history:
  - at: '2026-12-29T21:37:42Z'
    status: To Do
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up implementation task for the remedy chosen on GH #709 / TASK-3602 AC3 (Robert DM 2026-12-29 ~23:20 CET: "1. A  2. waiver: dit is het risico dat we bij Interagas accepteren."; Sergeant D option A entry 708, 2026-12-26 08:22 local): on a PIC gateway where the setpoint did not reach the boiler (MsgID 1 missing), a SAT PWM pause sends CH=0 with the calculated setpoint instead of CS=10; the boiler-fault stop stays CS=10/CH=0. Risk accepted by Robert for the Intergas Kombi Kompakt HReco 36 case (a boiler with CH=0 above 10 C may ignite; AC5 waiver in TASK-3602). Facts: SATcontrol.ino:1831-1834, 2659-2682 (PWM pause path); SATcontrol.ino:2807 and :6121 (TASK-3601 warning bCsNotDelivered); SATtypes.h:498. Related: TASK-3602, TASK-3601, TASK-3221.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On a PIC gateway where the setpoint did not reach the boiler (MsgID 1 missing), the SAT PWM pause sends CH=0 with the calculated setpoint (option A) instead of CS=10.
- [ ] #2 The boiler-fault stop stays CS=10/CH=0, and normal modulation and non-PIC behaviour are unchanged.
- [ ] #3 Tests: host tests red on the old code and green on the fix (PWM pause with setpoint not delivered; boiler-fault stop).
- [ ] #4 Bench on an Original OTGW with a thermostat that stops MsgID 1: the PWM pause sends CH=0 with the calculated setpoint; measurements quoted in the notes.
- [ ] #5 ADR/register note if needed: Sergeant D register entry 708 and the TASK-3601 warning referenced; an ADR amendment only if a decision changes (docs do not edit ADRs).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 19:01 Q13 = A (Robert, DM 1587908064584147035): ADR-433 Accepted (option A). Claude-architect publishes the Accepted sha.

2026-12-30 19:04: AC4 (bench on an Original OTGW with a thermostat that stops sending MsgID 1) is not done; no waiver; the task stays open. Listed in the 2.0.2 release notes Not verified.
<!-- SECTION:NOTES:END -->

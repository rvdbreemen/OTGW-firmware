---
id: TASK-3600
title: >-
  SAT on PIC boards: deliver the control setpoint when the thermostat sends no
  MsgID 1 (AA=1 plus a UI= slot)
status: To Do
assignee: []
created_date: '2026-12-19T21:16:20Z'
updated_date: '2026-12-19T21:32:25Z'
labels:
  - sat pic bug
dependencies: []
priority: high
ordinal: 3597000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a PIC board the PIC only substitutes SAT CS= into a MsgID 1 write that the thermostat sends (OTGW-Protocol.md:140-142, gateway.asm MessageID1 :2799-2833). A thermostat that sends MsgID 1 only during its own heat demand leaves SAT with CH enable as its only lever: the CS=, and MM= the same way (MsgID 14), never reach the boiler. Seen in field frame data for GH #709 (kept local). PIC 6.8 sends MsgID 1 as a WRITE with the user CS when it is an alternative (gateway.asm:2807-2809, 2812, 2822-2828); alternatives go only into slots of Data-IDs 0..127 the boiler rejected 3 times or that UI= marks unknown (:2399-2418, :3519-3538; IDs 128+ are never blacklisted, :3526-3527). Default alternative list 116..123 (:5521). Decide and implement how SAT gets its CS onto the bus in that case.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A decision by Robert on the delivery mechanism is recorded in the task notes with his words
- [ ] #2 The chosen mechanism puts SAT CS on the bus as R MsgID 1 frames while the thermostat sends none, shown on a bench capture
- [ ] #3 Disabling SAT or a CS=0 hand-back removes every PIC setting SAT added, so the PIC never sends Tset 0 in an alternative slot, shown by a host test and a bench capture
- [ ] #4 No change on OT-Direct boards
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Slot budget check 2026-12-19 (Robert asked whether the many commands we send leave room): CS=, CH=, MM= and PR= use no free slot (they modify MsgID 1/0/14 frames the thermostat sends, or are serial only); only PM= (priority message, before alternatives, gateway.asm:3464-3470) and rare SH=/SW=/TP= use one. With UI=16 on a thermostat that writes MsgID 16 often, most of those slots remain for alternatives; MsgID 1 then gets one in nine with the default list 116..123 plus 1 (unsupported 116..123 are dropped after 3 unknowns, gateway.asm:2450-2451). Real risks of option A: the thermostat gets Unknown-DataID on its MsgID 16 write (OTGW-Protocol.md:206), reaction is brand dependent; unknown how long a boiler holds Tset between MsgID 1 frames; UI/AA/DeleteAlt change PIC EEPROM persistently; Tset 0 in the alternative slot after SAT releases (gateway.asm:2822-2828). Decision with Robert 2026-12-19: detection first (TASK-3601), then option A as opt-in after a bench test with a thermostat that sends no MsgID 1.

Correction by Robert 2026-12-19 22:27: option A is NOT the least-impact option (it changes PIC EEPROM, the thermostat exchange and the release path). Impact order low to high: detection (TASK-3601), user thermostat setting, SAT degraded CH-only mode, PIC slots (A, opt-in only). Remedy choice: TASK-3602.
<!-- SECTION:NOTES:END -->

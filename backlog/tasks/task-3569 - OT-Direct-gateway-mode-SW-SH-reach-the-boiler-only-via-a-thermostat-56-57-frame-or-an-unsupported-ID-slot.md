---
id: TASK-3569
title: >-
  OT-Direct gateway mode: SW=/SH= reach the boiler only via a thermostat 56/57
  frame or an unsupported-ID slot
status: To Do
assignee: []
created_date: '2026-12-18T10:06:13Z'
updated_date: '2026-12-25T20:15:20Z'
field_updated_at:
  content: '2026-12-25T20:15:20.214Z'
labels:
  - needs-maintainer-ok
  - ot-direct
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1464000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tester (OTGW32, OT-Direct, Nefit thermostat) reports that the DHW setpoint (SW=, MsgID 56) did not work in gateway mode, with standalone DHW on, max flow 62 (SH=) and max modulation 100 (MM=) set. In OT-Direct gateway mode with a thermostat on the bus, SW= and SH= reach the boiler only in the thermostat's own 56/57 frame or in an alternative slot (a thermostat READ of an ID the boiler does not support). A thermostat that never asks or writes 56 or 57 and leaves no such slot never delivers them. Request from a tester, not decided, not released.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Gateway-mode capture (otframes.log) after SW=55 with standalone DHW on, plus MsgID 6 and the Unknown counters from the OT-Direct status, showing whether any WRITE 56 reaches the boiler on his unit
- [ ] #2 Decision from Robert whether OT-Direct must deliver SW= and SH= without depending on an unsupported-ID slot; if yes an ADR via adr-kit (Proposed) first
- [ ] #3 If yes: red-first host test, then bench proof with frame counts before and after
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Facts F, readings R, from origin/dev e747b52be (OTDirect.ino) and other-projects/otgw-6.8/gateway.asm, read 2026-12-18. Common rule (F): in gateway mode with a thermostat connected the gateway sends no frame of its own between thermostat frames except in an alternative slot (OTDirect.ino:1320-1322 otdOwnFramesAllowed, gate :2370, otdAltSlotTaken :2534-2560, dispatch :3002). A slot is a thermostat READ of a Data-ID the boiler answered Unknown-DataID 3 times, or UI= (otdIsAltSlot :2493-2498). In that slot the thermostat gets Unknown-DataID and the queued command goes to the boiler (queue first, :2544-2545).

F, SW= (ID 56) and SH= (ID 57): SW= queues a WRITE and sets an override (enqueueWriteCommand :3125-3142, handlers :4297-4318 and :4320-4341). It reaches the boiler (a) when the thermostat READs 56 or 57: rewritten ONCE into a WRITE with the SW or SH value, only if MsgID 6 is cached and its LB bit0 (56) or bit1 (57) is set (otdInitSW :4306, otdBoilerAllowsWrite :3307-3309, otdRelayRewriteRead :3311-3322, from applyOverrides :939-944); (b) when the thermostat WRITEs 56 or 57: its value is substituted (:947-957); (c) as an own WRITE in an alternative slot. Otherwise it never leaves.

F, MM= (ID 14): queue and override (:4343-4367). (b) and (c) apply. There is no read-to-write rewrite for ID 14 in OT-Direct (otdRelayRewriteRead covers 27, 56 and 57 only). In gateway mode with a thermostat the schedule (including the MsgID 6 read, OTDirect.ino:267) also runs only in alternative slots.

R, for this tester: his thermostat asks IDs 0,1,2,3,5,9,14,16,17,24,25,57 (taken from a master-mode capture, so only the ID list is evidence, not gateway behaviour). MM= works through (b): the thermostat writes ID 14 (7 frames). SH= works through (a) only if MsgID 6 is cached with bit1, which may stay empty because ID 6 is read only in alternative slots. SW= has no thermostat ID 56 at all, so it depends on an alternative slot (c); a likely one is ID 9 once the boiler answered it Unknown 3 times, not seen in a gateway-mode capture. UNVERIFIED. This fits his report that the DHW setpoint did not work in gateway mode.

PIC (gateway.asm 6.8), F: SW= sets dhwsetpoint1/2 and INITSW (:4179-4182). MessageID56 :3135-3148: a thermostat READ or WRITE of 56 becomes a WRITE with the SW value when a setpoint exists and (the thermostat wrote, or INITSW is set); the response path clears INITSW (:3149). An alternative slot also sends the INITSW init message (:3447-3448, Alternative :3418). Same for 57 (:3171). MM=: SetMaxModLevel :4794-4807; MessageID14 :2965-2978 turns any thermostat frame with ID 14 into a WRITE with the MM value while a user value exists (SysMaxModLevel clear, :383, :4806). R: the PIC also needs the thermostat's 56/57/14 frame or an alternative slot; it differs from OT-Direct by rewriting a thermostat READ 14 and by the init message in an alternative slot. PIC MsgID 6 init (AdminMessages) not traced; hardware behaviour not verified.

Capture that settles it: a gateway-mode otframes.log of that unit after SW=55 with standalone DHW on (look for any R WRITE of MsgID 56), plus MsgID 6 and the Unknown counters in /api/v2/otdirect/status. No ADR and no code yet. Created by otgw-poc-dev at the coordinator's request, 2026-12-18 11:02. No milestone set, the coordinator decides.

Milestone set by Robert, interactive CLI, before 15:01 (table 'Milestones' answered 'Ja, zo toepassen')
<!-- SECTION:NOTES:END -->

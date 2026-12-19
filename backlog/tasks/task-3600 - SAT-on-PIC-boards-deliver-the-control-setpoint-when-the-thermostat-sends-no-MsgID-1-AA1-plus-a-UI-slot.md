---
id: TASK-3600
title: >-
  SAT on PIC boards: deliver the control setpoint when the thermostat sends no
  MsgID 1 (AA=1 plus a UI= slot)
status: To Do
assignee: []
created_date: '2026-12-19T21:16:20Z'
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

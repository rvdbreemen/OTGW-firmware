---
id: TASK-3862
title: >-
  OT-Direct master mode: BS= with a full queue is answered as done but is not
  sent
status: To Do
assignee: []
created_date: '2026-12-25T15:26:46Z'
labels:
  - bug
  - ot-direct
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3818000
workflow_history:
  - at: '2026-12-25T15:26:49Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
BS= sets the room setpoint that the boiler gets (MsgID 16). In OT-Direct master mode, without a thermostat, the gateway sends that message itself. When the queue to the boiler is full, the message is dropped, but the command is still answered as done.

Robert, interactive in the coordinator session, 2026-12-25, about 16:17: "Ook vóór RC3".

Read in the code of dev, not run: the BS= branch of handleOTDirectCommand() in OTDirect.ino does not look at the result of enqueueWriteCommand() and then writes the normal answer. The function itself does return "refused" to its caller, so the answer and the result disagree. The new value is already kept as the BS= value, but it is not in the list of messages that are sent again and again, so it does not go out later by itself. The MQTT room_setpoint keeps its value only after the message fitted in the queue.

The fault is older than TASK-3860. The second reader of that change found it (OTGW-field-data/_comms/rc3-net-20261225/notes/919.txt, limit c).

Build number 920, otgw-dev, before RC3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A BS= in master mode that does not fit in the queue is reported as refused, not answered as done, and nothing is lost without a word.
- [ ] #2 After a refused BS= the value that the gateway keeps agrees with what is really sent to the boiler.
- [ ] #3 A host test on the real code is red on the old code and green on the fix, for criteria 1 and 2.
- [ ] #4 BS= in gateway mode, BS=0, and BS= while a TT= or TC= is active behave as before.
- [ ] #5 evaluate.py --quick shows no new FAIL.
- [ ] #6 Bench on an OTGW32 in master mode: BS= with a full queue is reported as refused, or the notes say why this cannot be shown on a unit.
<!-- AC:END -->

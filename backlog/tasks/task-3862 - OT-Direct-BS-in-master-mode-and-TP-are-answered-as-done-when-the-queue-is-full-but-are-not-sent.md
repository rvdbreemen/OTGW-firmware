---
id: TASK-3862
title: >-
  OT-Direct: BS= in master mode and TP= are answered as done when the queue is
  full, but are not sent
status: In Progress
assignee:
  - otgw-dev
created_date: '2026-12-25T15:26:46Z'
updated_date: '2026-12-25T19:56:11Z'
field_updated_at:
  content: '2026-12-25T19:56:11.070Z'
  status: '2026-12-25T19:56:11.070Z'
  assignee: '2026-12-25T19:56:11.070Z'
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
  - at: '2026-12-25T19:56:11Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
BS= sets the room setpoint that the boiler gets (MsgID 16). In OT-Direct master mode, without a thermostat, the gateway sends that message itself. When the queue to the boiler is full, the message is dropped, but the command is still answered as done.

Robert, interactive in the coordinator session, 2026-12-25, about 16:17: "Ook vóór RC3".

Read in the code of dev, not run: the BS= branch of handleOTDirectCommand() in OTDirect.ino does not look at the result of enqueueWriteCommand() and then writes the normal answer. The function itself does return "refused" to its caller, so the answer and the result disagree. The new value is already kept as the BS= value, but it is not in the list of messages that are sent again and again, so it does not go out later by itself. The MQTT room_setpoint keeps its value only after the message fitted in the queue.

TP= (read or write a slave parameter) has the same fault: when the message does not fit in the queue, only a debug line says so and the normal answer is still written. Here the caller is not told either, because the branch does not mark the command as refused. Robert, interactive in the coordinator session, 2026-12-25, about 16:35: "Ja, in dezelfde taak".

The BS= fault is older than TASK-3860. The second reader of that change found it (OTGW-field-data/_comms/rc3-net-20261225/notes/919.txt, limit c).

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
- [ ] #7 A TP= that does not fit in the queue gets no normal answer and is reported as dropped. A host test on the real code is red on the old code and green on the fix.
- [ ] #8 The static RAM of the image does not grow.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25: TP= added to this task, with criteria 7 and 8, on the word of Robert (about 16:35, quoted above).

2026-12-25 19:51, note of otgw-dev, entered by otgw-docs. Known effect of TASK-3774 (beta.897, not on dev yet), agreed with otgw-dev-2: with that change an OTGW32 without a thermostat sends about one message per second, and commands take turns with the schedule. ADR-378 estimates up to 24 s for twelve waiting commands, where it was about 3 s. A full queue is therefore more likely than before. Until TASK-3860 (beta.932) and TASK-3862 (beta.933) are on dev, a TT=, TC=, BS= or TP= that does not fit is still answered as done. Not measured on a unit.
New build numbers: TASK-3860 is beta.932 (was 919), TASK-3862 is beta.933 (was 920).
<!-- SECTION:NOTES:END -->

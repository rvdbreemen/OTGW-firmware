---
id: TASK-3860
title: >-
  OT-Direct: repair the six findings of the review of the room setpoint override
  (TT= and TC=)
status: To Do
assignee: []
created_date: '2026-12-25T14:18:54Z'
labels:
  - bug
  - ot-direct
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3816000
workflow_history:
  - at: '2026-12-25T14:18:56Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-25, asked at 14:55 and answered by 15:17, exact minute not recorded: "Alles repareren", on the review of TASK-3571, before RC3.

The review was done by reading the code, nothing was run: OTGW-field-data/_comms/task-3571-20261225/review-3d29236ce.md. The numbers are those of the review. Findings 3 and 4 come from 3d29236ce (TASK-3571), the other four are older.

2. When a TC= does not fit in the queue to the boiler, the command is still answered as done, and SAT does not try again until its target changes.
3. A second TT=0 does not send the zero for MsgID 100 again. When the first one was lost, the boiler keeps the old flags.
4. GW=2 and TC=21 in one pass, with OTDenableslave off and a thermostat connected: TC= is confirmed and then cleared without a word.
5. TT=0 just before the first message of a thermostat: the waiting zero for MsgID 100 still goes out after the switch to gateway mode. ADR-376 says that it must not.
6. "Dropped" can be reported while the override is active: MsgID 16 did fit in the queue and MsgID 100 did not.
7. A new command replaces a waiting one with the same MsgID in its old place. When the queue was asked to empty itself just before, the new value is lost. MsgID 16 comes again within 15 s, MsgID 100 does not.

Not in this task: finding 1, what happens when Push setpoint is switched off while SAT runs. That is a question for Sergeant D.

Build number 919, otgw-dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Finding 2: a TT= or TC= that does not fit in the queue is not answered as done, and SAT sends its value again without a change of the target.
- [ ] #2 Finding 3: a second TT=0 or TC=0 in master mode without a thermostat sends the zero for MsgID 100 again.
- [ ] #3 Finding 4: a TC= in the same pass as GW=2 stays in force or is reported as refused; it is never confirmed and then lost.
- [ ] #4 Finding 5: after the switch to gateway mode no waiting write of MsgID 16 or 100 from an override goes to the boiler.
- [ ] #5 Finding 6: the answer and the state of the override agree with what really went into the queue.
- [ ] #6 Finding 7: a command that comes after a request to empty the queue is not lost, also when it takes the place of a waiting one.
- [ ] #7 Each of 1 to 6 has a host test on the real code that is red on the old code and green on the fix.
- [ ] #8 The tests of TASK-3571 and TASK-1728 are green, and the PIC and OT-Direct gateway mode behave as before.
- [ ] #9 evaluate.py --quick shows no new FAIL.
- [ ] #10 Bench on an OTGW32 in master mode without a thermostat: TT= and TC= still write MsgID 16 and 100, and TT=0 ends that, also when it is sent twice.
<!-- AC:END -->

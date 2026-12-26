---
id: TASK-3777
title: >-
  SAT: after a thermostat loss of more than 3 s the target temperature is sent
  again (TC=)
status: In Progress
assignee:
  - '@otgw-dev'
created_date: '2026-12-23T18:21:31Z'
updated_date: '2026-12-26T19:27:29Z'
field_updated_at:
  status: '2026-12-26T09:39:40.416Z'
  assignee: '2026-12-26T09:39:40.416Z'
  content: '2026-12-26T19:27:29.939Z'
labels:
  - firmware
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3736000
workflow_history:
  - at: '2026-12-23T18:23:33Z'
    status: To Do
  - at: '2026-12-26T09:39:40Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, vier in 2.0.0 (Recommended)". Found by reading origin/dev deb2301e3, not reproduced yet. After the thermostat has been away for more than 3 s and comes back, SAT does not send TC= again until its target changes, so the thermostat may miss the value. Check the register entries on SAT and the thermostat first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With Push setpoint on, SAT sends its target temperature (TC=) once more when the gateway reported the thermostat lost and it is back, without a change of the target. With Push setpoint off nothing is sent, and a thermostat that refuses gets no second try
- [ ] #2 A host test is red on the old code and green on the fix
- [ ] #3 With Push setpoint and Follow thermostat on: when the user changed the setpoint on the thermostat while it was disconnected, SAT sends nothing at its return and takes over the value of the thermostat. Host test, red on a version that sends SAT's old target
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: the title said "room temperature"; TC= carries the target temperature. Criterion 1 has the two limits of Robert, interactive in the coordinator session, 2026-12-26, 09:57, passed on by the coordinator: "Ja, één keer". The question and its options are in the local file _comms/task-3777/question.md. Register entry 709, which amends entry 16 for this case.

Robert, interactive in the coordinator session, 2026-12-26, asked between about 19:47 and 20:04, passed on by the coordinator: "Wat 27 dec klaar is (Recommended)", to the question what happens with TASK-3705, TASK-3777, TASK-3779 and TASK-3881 in 2.0.0. The option said: what is done and tested on 27 December goes into 2.0.0; the rest goes to 2.0.1, with his waiver and as a known issue. So this task stays on 2.0.0 until the end of 27 December. And on this task: "Ja, één keer (Recommended)": after the thermostat was away, SAT sends its target once more (option A). The criteria stay as they are. The limit of option A, as the coordinator wrote it down that day: a change made on the thermostat while it was disconnected is lost.

Robert, interactive in the coordinator session, 2026-12-26, before 20:21, passed on by the coordinator: "Draai overnemen (Recommended)", to the question what happens when somebody turned the thermostat while it was disconnected: SAT sends nothing and takes over the value of the thermostat. #3 added for this, text by otgw-docs. It replaces the limit in the note above, which said that such a change is lost. "Ja, één keer" stays for a return without a change (#1).

Register entry 712 (local, not pushed yet) holds this choice; it amends entry 709. With Follow thermostat off, entry 709 stays: SAT sends its target once.
<!-- SECTION:NOTES:END -->

---
id: TASK-3777
title: >-
  SAT: after a thermostat loss of more than 3 s the target temperature is sent
  again (TC=)
status: In Progress
assignee:
  - '@otgw-dev'
created_date: '2026-12-23T18:21:31Z'
updated_date: '2026-12-26T09:39:40Z'
field_updated_at:
  content: '2026-12-26T09:12:26.453Z'
  status: '2026-12-26T09:39:40.416Z'
  assignee: '2026-12-26T09:39:40.416Z'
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
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: the title said "room temperature"; TC= carries the target temperature. Criterion 1 has the two limits of Robert, interactive in the coordinator session, 2026-12-26, 09:57, passed on by the coordinator: "Ja, één keer". The question and its options are in the local file _comms/task-3777/question.md. Register entry 709, which amends entry 16 for this case.
<!-- SECTION:NOTES:END -->

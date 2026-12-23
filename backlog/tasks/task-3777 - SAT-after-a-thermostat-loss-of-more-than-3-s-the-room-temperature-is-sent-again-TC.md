---
id: TASK-3777
title: >-
  SAT: after a thermostat loss of more than 3 s the room temperature is sent
  again (TC=)
status: To Do
assignee: []
created_date: '2026-12-23T18:21:31Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, vier in 2.0.0 (Recommended)". Found by reading origin/dev deb2301e3, not reproduced yet. After the thermostat has been away for more than 3 s and comes back, SAT does not send TC= again until its target changes, so the thermostat may miss the value. Check the register entries on SAT and the thermostat first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 When the thermostat is back SAT sends the current value again without a change of the target
- [ ] #2 A host test is red on the old code and green on the fix
<!-- AC:END -->

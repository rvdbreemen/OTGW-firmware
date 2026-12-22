---
id: TASK-3302
title: >-
  SAT tests: real-code tests for modulation reliability and the setpoint sync
  check (both implementations)
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-07T04:54:19Z'
updated_date: '2026-12-22T12:00:54Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1274000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Rules 24 and 29 of the rule to test map have no test of the real function. satCheckSetpointSync (SATcontrol.ino:6296-6320, 1.0 C threshold) and the MQTT publisher copy (SATcontrol.ino:5781-5792, 0.5 C threshold) are two implementations. The test records what each does; it does not decide which threshold is right. No change of SAT behaviour, tests only. Source: docs/sat/sat-msgid-inventory.md section Rule to test map (TASK-3181 AC3), origin/dev e9acbee35.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test compiles the real satUpdateModulationReliability and asserts the 8 sample minimum, the 3 of 8 rule at 3.0 percent and the flame-on only sampling
- [ ] #2 A test compiles the real satCheckSetpointSync and asserts the 1.0 C threshold, the 60 s debounce, the sent below 1.0 return and the reset on the first match
- [ ] #3 A test compiles the MQTT publisher copy and asserts its 0.5 C threshold, bActive requirement and own 60 s debounce
- [ ] #4 Each new test goes red on a mutant of the code it targets (mutant diff and the red run quoted in the task notes) and green on the real code
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

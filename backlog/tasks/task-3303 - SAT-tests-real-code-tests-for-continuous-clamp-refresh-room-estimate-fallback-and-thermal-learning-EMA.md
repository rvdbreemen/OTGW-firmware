---
id: TASK-3303
title: >-
  SAT tests: real-code tests for continuous clamp refresh, room estimate
  fallback and thermal learning EMA
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-07T04:55:28Z'
updated_date: '2026-12-22T12:01:04Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1275000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Rules 7, 17 and 22 of the rule to test map have gaps where no test calls the real function. No change of SAT behaviour, tests only. Source: docs/sat/sat-msgid-inventory.md section Rule to test map (TASK-3181 AC3), origin/dev e9acbee35.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test compiles the real satContinuousClampRefresh and asserts the fault and hot water gate (SlaveStatus 0x05), the 5 s timer, the floor at SAT_MIN_SETPOINT and the cap at satEffectiveMaxSetpoint
- [ ] #2 A test drives the room estimate fallback (satEstimateRoomTemp, source F, bFallbackActive) with the real code instead of a NaN stub
- [ ] #3 A test asserts the thermal learning EMA (alpha 0.1, the 24 h valid threshold, the sample range gate) on the real satUpdateThermalLearning
- [ ] #4 Each new test goes red on a mutant of the code it targets (mutant diff and the red run quoted in the task notes) and green on the real code
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

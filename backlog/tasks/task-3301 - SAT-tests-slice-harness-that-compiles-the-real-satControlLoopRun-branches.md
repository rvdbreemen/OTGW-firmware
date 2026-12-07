---
id: TASK-3301
title: 'SAT tests: slice harness that compiles the real satControlLoopRun branches'
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-07T04:53:10Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1273000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today satControlLoopRun cannot be sliced by the host harness, so its branches are tested by source greps only (rules 11 to 16 and 26 of the rule to test map). Build a harness that compiles the real branches from SATcontrol.ino and drive them. No change of SAT behaviour, tests only. Source: docs/sat/sat-msgid-inventory.md section Rule to test map (TASK-3181 AC3), origin/dev e9acbee35.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host harness compiles the real satControlLoopRun branches: boiler fault skip (SATcontrol.ino:8581-8587), hot water (:8527 satSendMMDuringDhw), PWM at-max exit to continuous (:8797-8801), cold override CS to SAT_MIN_SETPOINT (:8887-8891), tolerance band input _sat_tolErr (:8723), diagnostic events caller (:8896-8912), with line numbers re-checked on the then current origin/dev
- [ ] #2 One test per branch asserts an output of the real code (command sent or not, mode, CH bit), not a source grep
- [ ] #3 Each new test goes red on a mutant of the code it targets (mutant diff and the red run quoted in the task notes) and green on the real code
- [ ] #4 python scripts/run_tests.py on the new test files is green and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

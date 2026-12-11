---
id: TASK-3412
title: >-
  SAT: put plan option C (a minimum dwell or hysteresis between continuous and
  PWM) to Sergeant D after the 2.0.0 stable (TASK-3151 AC2 follow-up)
status: To Do
assignee: []
created_date: '2026-12-11T13:37:17Z'
labels:
  - sat
  - needs-sergeant-d
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1346000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3151 AC2. Robert let AC2 lapse with the option 'A: laten vervallen' (interactive 13:56 on 2026-12-11, answer batch relayed by the coordinator): the replay tool is open loop and cannot count continuous/PWM switches, and the field counts on released code take its place. ADR-305 left plan option C open: a minimum dwell or hysteresis that thermo-nova does not have (ADR-305: 'If one is wanted, plan option C is a new decision for Robert'; consequence: 'A target step can still push the duty to 1.00 and saturate. Mitigation: option C stays open'). Risk that stays: a unit with an oversized boiler can keep switching 50 to 60 times a day (field counts in the TASK-3151 notes, builds 496 and 504, not the current code). This task puts option C to Sergeant D through BlueFlame after the 2.0.0 stable is out, with fresh field counts from released code, one question per message. Milestone 2.1.0: not part of the 2.0.0 gate.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After the 2.0.0 stable is out, the count of continuous/PWM switches per day is repeated on units that run the released code (field data, builds and method named); the numbers are quoted next to the earlier counts of TASK-3151
- [ ] #2 Plan option C is put to Sergeant D through BlueFlame, one question per message, with the counts, the options with their consequences and a recommendation; his answer is recorded in the register (number cited) before any code
- [ ] #3 If his answer changes behaviour, a task for it is created from the answer; if not, this task closes with the entry number and no code change
<!-- AC:END -->

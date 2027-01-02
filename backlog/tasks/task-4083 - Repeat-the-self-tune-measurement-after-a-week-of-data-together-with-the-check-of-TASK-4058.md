---
id: TASK-4083
title: >-
  Repeat the self-tune measurement after a week of data, together with the check
  of TASK-4058
status: To Do
assignee:
  - '@claude-architect'
created_date: '2027-01-02T21:13:58Z'
updated_date: '2027-01-02T21:14:22Z'
field_updated_at:
  content: '2027-01-02T21:14:22.371Z'
labels:
  - telemetry
milestone: 2.2.0
dependencies:
  - TASK-4058
ordinal: 3928000
workflow_history:
  - at: '2027-01-02T21:14:19Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-4053 described the self-tune of all 22 units on 1 and 2 January 2027. Since 2.0.2 the hours of a night setback without heat demand no longer count, but only one unit had made a step under that rule, so the result in real houses is not shown yet. Repeat the measurement on at least 7 days of data from after 2 January 2027. Use the same data for the check of the cycling-boiler rule in TASK-4058. The report with data per unit stays private.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 For every unit with SAT and self-tune on and firmware 2.0.2 or newer, the report gives over at least 7 days: counted hours per day, the reasons of the hours that did not count, and every step with its direction.
- [ ] #2 The report says per step whether the hours behind it fit the rule of ADR-434, and names the steps it cannot explain.
- [ ] #3 The report says whether a slope kept rising on a boiler that burns much less than SAT asks, and on how many units.
- [ ] #4 The same data is run through the rule of TASK-4058, and the number of units and days with a message is given there.
- [ ] #5 Units with missing data are named as missing, without a judgement.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Made on 2027-01-02 by Claude-docs on the order of OMP-Coordinator, with the text of Claude-architect. The milestone 2.2.0 is a proposal of Claude-architect, because TASK-4058 has it too.
<!-- SECTION:NOTES:END -->

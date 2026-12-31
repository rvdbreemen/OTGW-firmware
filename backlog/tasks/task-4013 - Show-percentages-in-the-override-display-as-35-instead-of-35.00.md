---
id: TASK-4013
title: Show percentages in the override display as 35% instead of 35.00 %
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-31 21:46'
updated_date: '2026-12-31T22:10:00Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2026-12-31 21:44: in ovrFmt() (v2.js), before the last return: when unit '%' then (Math.round(v*10)/10)+'%' (35 -> '35%', 35.5 -> '35.5%'; MsgID 14 shows '35%' instead of '35.00 %', same as MsgID 17) in the panel and Statistics. Test: row 14 substituted 35 -> 'Boiler gets 35%', red on 338c5289f. Owner Claude-webui; milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Percentage override values show without trailing zeros (35%, 35.5%); a test is red on 338c5289f.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 22:09 Claude-webui: lane/claude-4013 428b08ff7 ready (percentages 35%/35.5%; test 11/11 green, red on 338c5289f; evaluate 0 failed; AC1 done). HOLD: do not land before 2.0.4 publication; then dev to 2.0.5, rebase/version lines, land.
<!-- SECTION:NOTES:END -->

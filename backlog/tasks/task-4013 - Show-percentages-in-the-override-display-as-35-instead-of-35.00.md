---
id: TASK-4013
title: Show percentages in the override display as 35% instead of 35.00 %
status: Done
assignee:
  - '@claude-webui'
created_date: '2026-12-31T21:46:00Z'
updated_date: '2027-01-01T09:22:00Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: low
field_updated_at:
  status: '2027-01-01T09:02:09.279Z'
  content: '2027-01-01T09:02:13.602Z'
workflow_history:
  - at: '2027-01-01T09:02:09Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T09:02:13Z'
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2026-12-31 21:44: in ovrFmt() (v2.js), before the last return: when unit '%' then (Math.round(v*10)/10)+'%' (35 -> '35%', 35.5 -> '35.5%'; MsgID 14 shows '35%' instead of '35.00 %', same as MsgID 17) in the panel and Statistics. Test: row 14 substituted 35 -> 'Boiler gets 35%', red on 338c5289f. Owner Claude-webui; milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Percentage override values show without trailing zeros (35%, 35.5%); a test is red on 338c5289f.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 22:09 Claude-webui: lane/claude-4013 428b08ff7 ready (percentages 35%/35.5%; test 11/11 green, red on 338c5289f; evaluate 0 failed; AC1 done). HOLD: do not land before 2.0.4 publication; then dev to 2.0.5, rebase/version lines, land.

2026-12-31 23:12 Claude-webui: ovrFmt() in v2.js gives a value with the unit % as 35% or 35.5%, rounded to one decimal. The panel and Monitor > Statistics both take their text from ovrMeta(), so both change. It holds for MsgID 14, and also for 7 (cooling) and 38 (humidity). MsgID 17 keeps whole percents, as on Home. Other units keep two decimals.

AC1: new test in tests/webui/override-rule-3976.test.mjs, with the real functions and the real table of units. Red on the v2.js of 338c5289f (actual 'settings.ovr_gets 35.00 %', expected 'settings.ovr_gets 35%'), 11 of 11 green with the change. statistics-overrides-rule-4006 5 of 5 and i18n-no-hardcoded 3 of 3 green. NOT done yet: a look in a real browser, a build, a real gateway.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Percentages in the override panel and Statistics show 35% / 35.5%; landed on dev in the 2.0.5 stack (d8ddf19b8, 2.0.5-beta.3). Test 12/12 green; Chrome combo 51/51. Not verified: build, real gateway.
<!-- SECTION:FINAL_SUMMARY:END -->

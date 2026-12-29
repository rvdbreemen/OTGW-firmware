---
id: TASK-3917
title: >-
  Web UI: Home and the graph show the outside temperature that SAT uses while
  SAT is on
status: To Do
assignee: []
created_date: '2026-12-27T12:58:46Z'
updated_date: '2026-12-29T19:44:12Z'
field_updated_at:
  content: '2026-12-29T19:44:12.739Z'
labels:
  - web-ui
  - sat
milestone: m-4
dependencies: []
references:
  - src/OTGW-firmware/data/v2.js
priority: medium
ordinal: 3873000
workflow_history:
  - at: '2026-12-27T12:58:51Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
With the weather service on, Home and the graph always show the Open-Meteo temperature (TASK-954), also when SAT uses another value, such as one that the user sends or that of the boiler. The Outside tile on SAT > Control does show the value of SAT. So two pages can show two outside temperatures. A tester on 2.0.0-beta.1017 saw a difference of 0.1 °C (#beta-testing, message 1586726955280236616). Only what the page shows changes; how SAT heats does not.

In the code (data/v2.js): fetchWeather() sets model.outside and model.wxValid, and MsgID 27 gives way to it. The value and the source of SAT are in GET /api/v2/sat/status: outside_temp and outside_src (sensor, weather or none).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test on the real page code (data/v2.js) is red before the change and green after: with SAT on, a valid weather value and another value in sat/status outside_temp, Home and the live graph show the value of SAT
- [ ] #2 With SAT off Home and the graph show what they show now; a test shows it
- [ ] #3 With SAT on and no valid outside temperature (outside_src none), Home and the graph do not show an old value; what they show then is written in the notes
- [ ] #4 The line Weather data by Open-Meteo.com next to the value on Home shows only when the value shown comes from Open-Meteo
- [ ] #5 The change makes no extra requests to the gateway while a page is open, or the notes say how many and why
- [ ] #6 Screenshots of Home and the graph before and after, with synthetic data
- [ ] #7 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, answer read back from the session log of 2026-12-27 12:56 UTC: "Taak voor 2.0.1 (Recommended)". The option said: only what is shown; RC5 and stable are not delayed.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->

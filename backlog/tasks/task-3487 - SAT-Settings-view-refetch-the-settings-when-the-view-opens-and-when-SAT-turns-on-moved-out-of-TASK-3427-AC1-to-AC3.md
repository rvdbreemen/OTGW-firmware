---
id: TASK-3487
title: >-
  SAT Settings view: refetch the settings when the view opens and when SAT turns
  on (moved out of TASK-3427 AC1 to AC3)
status: To Do
assignee: []
created_date: '2026-12-16T20:35:05Z'
labels:
  - webui
  - sat
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1396000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Moved out of TASK-3427 on 2026-12-16 (Robert's decision 'Splitsen', interactive 21:30 in the coordinator's CLI): the SAT Settings view refetches the settings model when it opens (satPageStart) and when SAT turns on. Web UI work, milestone 2.1.0, no promise. The ACs are the verbatim AC1 to AC3 of TASK-3427; TASK-3427 closes on its AC4 and AC5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 One settings GET when the SAT Settings view opens (the opening points are satPageStart at v2.js:7896 and the topic click at :5552, which today draws from setData without a request). Unsaved edits survive the refetch (fetchSettings keeps them, :5220 to :5234, TASK-1318), shown by the test of AC2 with an unsaved edit of another row. The API calls in flight stay within the number the device reports (rest_max_inflight), 2 when it reports none
- [ ] #2 Red-then-green page test, pattern tests/webui/sat-max-setpoint-3414.test.mjs (real v2.html and v2.js in headless Chrome against a fake device with synthetic data): the fake device reports follow thermostat off at page start and flips it to on after the first load; the test opens the SAT Settings view, chooses off, and the POST arrives. Red on the v2.js of origin/dev 8d3093d56 (old-vs-fix with OTGW_V2_JS or OTGW_DATA_DIR as in that test), green on the fix; the run command and its result are in the notes
- [ ] #3 The SAT page refreshes the settings model when the enabled flag turns on while the page is open: in the sat/status poll (d.enabled goes from off to on) or when the POST of the SAT header switch resolves, then exactly one settings GET (web-only trigger; no status field and no firmware change; approved by the coordinator 2026-12-12 as the reword of the earlier AC3 'status shows a different follow value'). The page test of AC2 covers it: the fake sat/enable POST flips follow on the device and the row shows on after the switch, GET count +1; a status poll that stays enabled causes no GET
<!-- AC:END -->

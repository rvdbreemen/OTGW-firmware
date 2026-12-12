---
id: TASK-3427
title: >-
  SAT Settings view refetches the settings when it opens (stale follow after an
  automatic switch-on, MQTT change or a second browser)
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-12T00:48:27Z'
labels:
  - webui
  - sat
milestone: 2.0.0
dependencies: []
references:
  - src/OTGW-firmware/data/v2.js
  - tests/webui/sat-max-setpoint-3414.test.mjs
priority: medium
ordinal: 1361000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by reading v2.js at origin/dev 8d3093d56 (code reading, not run in a browser). The settings model setData is filled at page start (v2.js:10729), when the Settings page is shown (:2316), after the max-setpoint slider POST (:8832, TASK-3414) and after the two onboarding wizards (:9750, :10027). The SAT page never refetches it: satPageStart (:7896) fetches the SAT status, the markers and the bounds only, and a click on a SAT Settings topic (:5552) draws the rows from setData with no request. A search of v2.js for follow_thermostat, satfollowthermostat, satfollow and followthermostat finds satfollowthermostat only at :1417, :4842 and :4952 (label, row spec, row group), so no code reads a follow value from a status answer. The row change handler (:5791) compares an edit with setData and drops it when equal, so after the device changed the value behind the page's back, choosing off equals the stale model and posts nothing. The value changes behind the page's back by an automatic switch-on of follow thermostat (TASK-3340 AC4, the lane is not on dev yet, per the coordinator), by an MQTT change or by a second browser. This is the mechanism TASK-3414 fixed for the slider path only
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 One settings GET when the SAT Settings view opens (the opening points are satPageStart at v2.js:7896 and the topic click at :5552, which today draws from setData without a request). Unsaved edits survive the refetch (fetchSettings keeps them, :5220 to :5234, TASK-1318), shown by the test of AC2 with an unsaved edit of another row. The API calls in flight stay within the number the device reports (rest_max_inflight), 2 when it reports none
- [ ] #2 Red-then-green page test, pattern tests/webui/sat-max-setpoint-3414.test.mjs (real v2.html and v2.js in headless Chrome against a fake device with synthetic data): the fake device reports follow thermostat off at page start and flips it to on after the first load; the test opens the SAT Settings view, chooses off, and the POST arrives. Red on the v2.js of origin/dev 8d3093d56 (old-vs-fix with OTGW_V2_JS or OTGW_DATA_DIR as in that test), green on the fix; the run command and its result are in the notes
- [ ] #3 Only if the test or a trace shows it necessary: the SAT page refreshes the settings model when a status answer shows a different follow thermostat value than the model. If it is not shown necessary, the notes say so with the evidence and the maintainer decides whether this AC is dropped
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order (message of 2026-12-12). Opened by otgw-docs at origin/dev 8d3093d56 in src/OTGW-firmware/data/v2.js: :10729 (fetchSettings() at page start), :2316 (p === 'settings' calls fetchSettings()), :8832 (fetchSettings() after the max_setpoint POST, comment TASK-3414), :9750 (close(); showPage('home'); fetchSettings(); startSatOnboarding('enable')), :10027 (go: close(); fetchSettings(); showPage('sat')), :5791 (var same = ('' + setData[k].value) === val ..., then delete setDirty[k]). Also opened: :5211 to :5240 fetchSettings (keepDirty, TASK-1318), :7896 satPageStart, :5552 topic click ('no request: the rows come from setData'), tests/webui/sat-max-setpoint-3414.test.mjs header. Not checked: whether the device status answer carries a follow value at all (the firmware REST side was not opened); TASK-3340 AC4 is unticked on origin/dev and its lane is not on dev (coordinator). Nothing was run in a browser.
<!-- SECTION:NOTES:END -->

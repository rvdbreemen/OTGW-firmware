---
id: TASK-3856
title: >-
  The outside temperature of the weather service stays "valid" after the fetches
  stop, and the web page keeps showing it as current
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-25T11:28:31Z'
updated_date: '2026-12-31T06:10:38Z'
field_updated_at:
  status: '2026-12-31T06:09:18.185Z'
  assignee: '2026-12-30T23:48:33.775Z'
  content: '2026-12-31T06:10:38.692Z'
labels:
  - webui
  - sat
milestone: 2.0.0
dependencies: []
references:
  - TASK-1937
  - TASK-3300
priority: high
ordinal: 3812000
workflow_history:
  - at: '2026-12-25T11:28:33Z'
    status: To Do
  - at: '2026-12-26T00:22:53Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 4, 5, 6, 7]}
  - at: '2026-12-31T06:09:18Z'
    from: In Progress
    status: In Review
    checked: {ac: [2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
When the gateway can no longer reach the weather service, the last outside temperature stays marked as valid for as long as the gateway runs. The web page takes that mark as "current" and goes on showing and recording the old value.

Found by otgw-webui by reading the code, not reproduced and not seen in the field.

Robert, interactive in the coordinator session, 2026-12-25 (asked 11:46, answered by 12:26): "Ja, vóór RC3".

What the code of dev 9ac8db879 does (read by otgw-docs, not run):
- state.sat.weather.bValid is set to true at the first good fetch (SATweather.ino:533) and is never set back.
- GET /api/v2/sat/weather sends it as "valid", next to age_seconds, the age of the value.
- The web page (v2.js, the weather poll around line 7313) looks at enabled and valid only. While it finds the value valid, it also ignores the outside temperature of the boiler (MsgID 27).

What is already right: SAT uses the value for at most 1 hour (satResolveOutsideTemp, SAT_OUTSIDE_VALID_MS), and the graph history in the gateway follows the same rule since TASK-1937. The final summary of TASK-1937 named this gap: "Not part of the fix: /api/v2/sat/weather still reports valid true."

Take care: bValid also means "there was a first good fetch". The weather loop uses it to choose between the quick first tries and the normal interval (SATweather.ino:665). Clearing it would change how often the gateway asks. The choice of the technique is for the implementer.

Related: TASK-3300, the weather option switched off (register entry 651). That is another case and stays its own task; agree on one meaning of "valid" for both.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A test with fetches that stop for more than 1 hour is red on the old code and green on the new code: GET /api/v2/sat/weather no longer says that the value is valid
- [x] #2 The web page then no longer shows or records the old weather value as current, and uses the outside temperature of the boiler (MsgID 27) when there is one. The firmware test is red on the old code. The page test shows that MsgID 27 fills the value after valid turns false (green on old and new page).
- [x] #3 After the next good fetch the value is valid again and the page shows it, without a restart of the gateway or a reload of the page
- [x] #4 How often the gateway asks the weather service does not change, neither for the first tries nor for the normal interval; shown by a test
- [x] #5 What SAT uses as outside temperature does not change; the existing tests of that choice are green
- [x] #6 Every other place that reads bValid is checked (debug text, "needs setup", device info, SAT simulation, the MQTT values); the notes say for each one whether it changes and why
- [x] #7 docs/api says what valid and age_seconds mean
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 12:28, coordinator: implementer otgw-dev-2, the part in the web page by agreement with otgw-webui. Build number 905.

Criterion 2 changed. Robert, interactive in the coordinator session, 2026-12-25 (passed on at 12:43): "Ja, aanpassen (Recommended)". Old text: "The web page then no longer shows or records the old weather value as current, and uses the outside temperature of the boiler (MsgID 27) when there is one; a page test is red on the old page and green on the new one". Reason: the page already takes MsgID 27 as soon as valid turns false, so a page test cannot be red on the old page; the fault is in the firmware.

2026-12-26 otgw-docs, evidence opened and read. On dev in 3a21af1cd (beta.905). #1: tests/test_weather_worker_handoff.py, old code red on "not valid after an hour" (1 of 19), new code 19 of 19 green. #4: the same test counts 20 fetches in an outage of 5 hours, on old and new code, and test_c4_backoff covers the first tries (again after 60 s, then 120 s). #7: docs/api/README.md and openapi.yaml in the commit. Run again on dev ecde73f20: green (OTGW-field-data/_evidence/docs-landing-ecde73f20/). Evidence: OTGW-field-data/_evidence/task-3856-3855/.

#5: the landing round of otgw-dev-2 ran 289 test files, 287 green. The 2 red ones (test_gate.py and test_rest_chunked_determinism.py) were faults of tests that dev already had, by its report; I did not run the whole round again.

Valid now has one meaning: the weather value is younger than 1 hour, the limit SAT already had, with the weather option on or off. Three things change after an hour without a good fetch: the weather values are not sent again on MQTT (the retained ones stay on the broker); the simulated boiler of SAT uses its own outside temperature; age_seconds stays filled, it was -1 whenever valid was false.

#6, every place that reads the mark (the list was checked with a search of the source on dev). SAT outside temperature and the graph history: no change, both had the 1-hour limit. outside_temp in the SAT status: 0.0 without a source is now shown as no value, also after an outage. Needs setup: now means never fetched since the start, so an outage does not bring it back. Telnet text and device info: not valid after 1 hour. MQTT and the SAT simulation: see the paragraph above.

Known and accepted by otgw-architect: with the longest interval (3600 s) the mark is off for the seconds between the end of the hour and the new value. SAT did the same already.

#2 and #3 stay open: both need the web page. The firmware side of #3 is green (valid again after the next good fetch). With the first values empty, valid is false and age_seconds is -1: seen on an OTGW32. A real fetch was NOT tested on a unit, weather is off there. Evidence: OTGW-field-data/_builds/2.0.0-beta.923+6454054.md, line of 00:46.

2026-12-31 00:42 AC handover (Claude-dev-2 -> coordinator): AC2 and AC3 -> Claude-webui.

2026-12-31 00:46 Claude-webui took over AC2 and AC3 from Claude-dev-2 (hand-over in 1fb8374d5, assigned by OMP-Coordinator). Plan: one page test in outside-weather-dropped.test.mjs: valid turns false, the old value goes away, MsgID 27 fills it, and after a good fetch the weather value is back without a reload. It runs in the browser slot of TASK-3976.

2026-12-31 07:12 Claude-webui, #2 and #3, the page. New test in tests/webui/outside-weather-dropped.test.mjs, in a real browser (headless Chrome) against a fake device: valid turns false, the old value leaves the model that Home and the graph copy, MsgID 27 fills it with its own value, and the next good fetch brings the weather value back on Home without a reload. 4 of 4 green on the page of 04370065c (2.0.3) and 4 of 4 on the page of TASK-3976 for 2.0.4; green on both by the text of the criterion. The firmware side was red on the old code (note of 2026-12-26).

Evidence: OTGW-field-data/_evidence/task-3856/ (two test logs). NOT tested: a real weather fetch or an outage on a unit. In Review for that reason: a field signal of a published release is still missing in these notes.

Correction: the note of Claude-webui above says 07:12; the time was 07:09 (time of commit 8accb1d95).
<!-- SECTION:NOTES:END -->

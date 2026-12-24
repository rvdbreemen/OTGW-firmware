---
id: TASK-3733
title: >-
  A setting typed with a decimal comma is stored as another value without any
  message
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T10:39:20Z'
updated_date: '2026-12-24T12:45:59Z'
field_updated_at:
  status: '2026-12-24T12:45:59.924Z'
  assignee: '2026-12-23T17:02:47.748Z'
  content: '2026-12-24T12:45:59.924Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3700000
workflow_history:
  - at: '2026-12-23T17:02:47Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T08:22:28Z'
    from: In Progress
    status: In Review
    checked: {ac: [3]}
  - at: '2026-12-24T09:16:30Z'
    checked: {ac: [1]}
  - at: '2026-12-24T12:44:04Z'
    checked: {ac: [2, 4]}
  - at: '2026-12-24T12:45:59Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tester (indigo_light) reported that a setting typed with a decimal comma does not keep the value. Code reading, nothing run: the v2 page sends float settings as typed text, the firmware parses up to the comma ("0,69" becomes 0, then the range is applied) and answers 200, and the page keeps showing the typed value until the settings are fetched again.
Fields on the same path that the reading names, where a comma changes control: satcoefficient, the SAT presets, satflowoffset, satflameoffset, satminstartsetpoint, satmaxsetpoint, satpwmswitchmargin, satboilercapacity, satboilerefficiency, satminpressure, satmaxpressure, satmaxpressdrop, otdsetbacktemp, the min and max consumption, the area weights, solar, the summer threshold, modsup, pvboost.
Integer settings use a number field; what a browser hands over for "1,5" there is not verified. The SAT-graph observation in the same reading is not part of this task.
Facts, citations and a repair sketch: OTGW-field-data/_comms/reading_indigo_comma_2026-12-23.md (origin/dev 4405f8bed).
Start after RC1, done before rc2. Robert, interactive 2026-12-23 11:35: "Ja, vóór RC2 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A test on the real code with a comma as input is red on the old code and green on the fix: "0,69" is kept as 0.69
- [x] #2 The same holds for every numeric field the reading names
- [x] #3 A value with a decimal point still works
- [x] #4 A wrong value (not a number) gives a visible message and does not change the stored setting
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
beta.809 (lane/task-3733-decimal-comma, on 914e28fa8): clampSettingFloat() reads the whole text as one number, with a decimal point or a decimal comma; anything else keeps the stored value. POST /api/v2/settings and /api/v2/sat/settings/<name> answer 400 'value must be a number' for the 46 decimal settings. The settings page turns a comma into a point, refuses text that is not a number and names the field; nothing of that save is posted.

Tests at the time of this commit: tests/test_settings_decimal_comma_3733.py 12 of 12 (old code: 8 fail), tests/webui/settings-decimal-comma-3733.test.mjs 4 of 4 (old page: 3 fail), 7 more test files green, evaluate.py --quick 0 failed. On beta.783 the same change was green in 35 Python and 36 page test files; the wide run on beta.809 is still running. Not compiled for the ESP32 and not on a unit yet.

Stays as it was: whole-number settings still go through atoi in the firmware (TASK-3782), a value out of range is limited without a message, and a refused value over MQTT gets no answer. New for users: a cleared decimal field is refused, before it was stored as 0.

2026-12-24: the code is on dev since 08:41 (9366793ea, code of beta.813).

Tests on fdd556fc7 (beta.809): 83 of 83 test files green, no skipped cases, evaluate.py --quick 0 failed and 0 warnings, 2026-12-24. AC1 to AC3: tests/test_settings_decimal_comma_3733.py, 12 of 12; 8 of 12 fail on the old code. AC4: tests/webui/settings-decimal-comma-3733.test.mjs, 4 of 4; 3 of 4 fail on the old page. Both benches confirmed it in 813 ("0,69" reads back 0.69, "55abc" is refused; ledger 2.0.0-beta.813+55ce1c4.md). Known gap: a JSON body with a comma on POST /api/v2/sat/settings/<name>, fixed in beta.821 (TASK-3782).

AC1 (otgw-docs, 2026-12-24): tests/test_settings_decimal_comma_3733.py 12 of 12, run again on dev; 8 of 12 fail on the old code. AC2 and AC4 stay open until beta.821 (TASK-3782) is on dev: a comma in a JSON body on the SAT settings route and text in a whole-number setting are only handled there.

Correction, 2026-12-24: beta.821 lapsed, the change of TASK-3782 is in beta.825 (coordinator). AC2 and AC4 wait for 825 on dev.

AC2 and AC4 waited for TASK-3782 (beta.825); it is on dev as c4501be1a and released in beta.835 (RC2).
AC2: tests/test_settings_decimal_comma_3733.py, 12 of 12 (8 of 12 red on the old code): test_the_scan_finds_every_named_field holds the fields of the reading, test_comma_and_point_store_the_same_in_every_float_setting stores a comma and a point for each. The JSON body on the SAT settings route: test_sat_settings_reads_the_whole_text_of_a_json_body in tests/test_settings_whole_number_3782.py.
AC4: tests/webui/settings-decimal-comma-3733.test.mjs, 4 of 4 (3 of 4 red on the old page): nothing is posted and the message names the field. Firmware: test_not_a_number_is_refused_and_nothing_is_stored; whole-number settings through TASK-3782.
Unit: .63, app of eab86695c, 11:58, PASS: 0,69 reads back 0.69, 55abc is refused, sat/settings/flow_offset 1,5 is stored as 1.5. Not every field was tried on a unit; the message on the page was seen in the page test only.
Stays as it was: a value out of range is limited without a message, and a refused value over MQTT gets no answer.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A setting typed with a decimal comma keeps its value, and text that is not a number is refused with a message. Public in 2.0.0-beta.835 (RC2).

"Host test" is tests/test_settings_decimal_comma_3733.py on the real code: 8 of 12 fail on the old code, 12 of 12 pass on eab86695c (_evidence/rc2-full/result.txt, 11:52).
AC1: test_the_reported_case. Bench: "0,69" reads back as 0.69 on both units on beta.813, and on the Classic with ESP32-S3 again on beta.835 (ledger 2.0.0-beta.835+eab8669, 11:58).
AC2: test_comma_and_point_store_the_same_in_every_float_setting stores a comma and a point in all 46 decimal settings that can be posted; the 32 fields of the reading are all among them. Bench on beta.835: satminconsumption, the flow offset in a JSON body (1,5 stored as 1.5), and 5,5 typed in Boiler minimum power on the page of the OTGW32 (ledger, 11:58 and 13:40).
AC3: the same test, and 0.75 on a unit (ledger 2.0.0-beta.813+55ce1c4, 07:23).
AC4: tests/webui/settings-decimal-comma-3733.test.mjs in headless Chrome, 3 of 4 fail on the old page, 4 of 4 pass on eab86695c (12:42): nothing is posted and the message names the field. Firmware: test_not_a_number_is_refused_and_nothing_is_stored; bench: 55abc gets 400 and the value stays.

Not tested on a unit: the other decimal settings one by one, and the message on the page.
Unchanged: a value out of range is limited without a message, and a refused value over MQTT gets no answer.
<!-- SECTION:FINAL_SUMMARY:END -->

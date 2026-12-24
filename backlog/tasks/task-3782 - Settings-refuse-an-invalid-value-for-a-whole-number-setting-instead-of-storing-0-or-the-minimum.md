---
id: TASK-3782
title: >-
  Settings: refuse an invalid value for a whole-number setting instead of
  storing 0 or the minimum
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T18:34:17Z'
updated_date: '2026-12-24T12:46:01Z'
field_updated_at:
  status: '2026-12-24T12:46:01.025Z'
  assignee: '2026-12-24T06:51:01.694Z'
  content: '2026-12-24T12:46:01.025Z'
labels:
  - firmware
  - rest
  - settings
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3741000
workflow_history:
  - at: '2026-12-23T18:36:33Z'
    status: To Do
  - at: '2026-12-24T06:51:01Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T12:44:05Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3]}
  - at: '2026-12-24T12:46:01Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:29: "Ja, taak in 2.0.0 (Recommended)". settingStuff.ino uses atoi(newValue) on about 40 lines (for example 1082, 1140, 1217); atoi gives 0 for text. Same silent failure as TASK-3733 for decimals. After TASK-3733; RC2 does not wait for it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Empty text, letters and a trailing remainder are refused with an error through REST, and the old value stays; red on the old code, green on the fix
- [x] #2 Values that are accepted today and are valid whole numbers stay accepted, stored settings load unchanged
- [x] #3 API docs and CHANGELOG describe the error
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
beta.825 (2026-12-24, lane-1x), on 5d0cbb4da: updateSetting() checks 40 whole-number settings before anything is stored; REST answers 400 (settings, sat/settings/<name>, otdirect/settings); over MQTT and from settings.ini the value is ignored with one debug line and the old value or the default stays.

The same commit repairs the SAT routes that read a value from a JSON body: a quoted value was cut off at a comma ("20,5" was stored as 20, "0,69" as 0). A quoted value without its closing quote now gets 400; a tab or new line in front of the value is skipped.

Evidence, host tests on the real code: tests/test_settings_whole_number_3782.py 18 of 18 on the fix; on beta.813 13 of 18 test functions fail. TASK-3733 test 12 of 12, test_sat_rest_contract_1496.py 17 of 17. Logs: OTGW-field-data/test-logs/task-3782-beta825/. Compatibility: in 179 version tags settings.ini always holds these 40 settings as plain integers.

Two second readings. The first found the cut-off JSON body; the second found that a body without its closing quote would switch SAT off, repaired and tested. Not done yet: build for the ESP32, the wide test run on the combined tip, a run on a unit.

On dev as c4501be1a, released in beta.835 (RC2). Evidence per criterion; "test" is tests/test_settings_whole_number_3782.py, on the real code, 18 of 18 on the fix and 13 of 18 red on beta.813 (logs OTGW-field-data/test-logs/task-3782-beta825).
AC1: test_every_setting_keeps_its_value_when_the_text_is_not_a_whole_number (40 settings), test_rest_answers_400_and_stores_nothing (the 36 that can be posted), test_sat_settings_answers_400 and test_ot_direct_settings_refuse_the_whole_request.
AC2: test_whole_numbers_are_stored_as_before and test_settings_ini_lines.
AC3: docs/api/README.md (the 400 lines of POST /api/v2/settings and of the OT-Direct settings) and CHANGELOG.md.
Unit: .63 (Classic S3), app of eab86695c, 11:58, PASS: for satbleinterval empty text, "abc" and 45.7 get 400 and the value stays (823 stored 10, 10 and 45); 45,0 and 50 are stored; 161 settings equal afterwards. One whole-number setting was tried on the unit, the others only in the test. Two earlier runs each had one FAIL by an error in the bench script, see the ledger.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A whole-number setting refuses empty text, letters and a trailing remainder, and keeps its value. Commit c4501be1a (beta.825), public in 2.0.0-beta.835 (RC2).

"Host test" is tests/test_settings_whole_number_3782.py on the real code: 13 of 18 fail on beta.813, 18 of 18 pass on eab86695c (_evidence/rc2-full/result.txt, 13:06).
AC1: test_every_setting_keeps_its_value_when_the_text_is_not_a_whole_number (40 settings), test_rest_answers_400_and_stores_nothing (the 36 that can be posted), test_sat_settings_answers_400 and test_ot_direct_settings_refuse_the_whole_request. Bench on the Classic with ESP32-S3: empty text, "abc" and 45.7 for satbleinterval get 400 and the value stays; beta.823 stored 10, 10 and 45 (ledger 2.0.0-beta.835+eab8669, 11:58).
AC2: test_whole_numbers_are_stored_as_before and test_settings_ini_lines. Bench: 45,0 and 50 are stored, 161 settings equal afterwards.
AC3: docs/api/README.md (the 400 answers of POST /api/v2/settings and of the OT-Direct settings) and CHANGELOG.md, read on dev.

Not tested on a unit: the other 39 whole-number settings, and the OT-Direct settings route (host test only).
Unchanged: over MQTT a refused value gets no answer, only a debug line.
<!-- SECTION:FINAL_SUMMARY:END -->

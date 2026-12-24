---
id: TASK-3782
title: >-
  Settings: refuse an invalid value for a whole-number setting instead of
  storing 0 or the minimum
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T18:34:17Z'
updated_date: '2026-12-24T08:40:25Z'
field_updated_at:
  status: '2026-12-24T06:51:01.694Z'
  assignee: '2026-12-24T06:51:01.694Z'
  content: '2026-12-24T08:40:25.129Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:29: "Ja, taak in 2.0.0 (Recommended)". settingStuff.ino uses atoi(newValue) on about 40 lines (for example 1082, 1140, 1217); atoi gives 0 for text. Same silent failure as TASK-3733 for decimals. After TASK-3733; RC2 does not wait for it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Empty text, letters and a trailing remainder are refused with an error through REST, and the old value stays; red on the old code, green on the fix
- [ ] #2 Values that are accepted today and are valid whole numbers stay accepted, stored settings load unchanged
- [ ] #3 API docs and CHANGELOG describe the error
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
beta.825 (2026-12-24, lane-1x), on 5d0cbb4da: updateSetting() checks 40 whole-number settings before anything is stored; REST answers 400 (settings, sat/settings/<name>, otdirect/settings); over MQTT and from settings.ini the value is ignored with one debug line and the old value or the default stays.

The same commit repairs the SAT routes that read a value from a JSON body: a quoted value was cut off at a comma ("20,5" was stored as 20, "0,69" as 0). A quoted value without its closing quote now gets 400; a tab or new line in front of the value is skipped.

Evidence, host tests on the real code: tests/test_settings_whole_number_3782.py 18 of 18 on the fix; on beta.813 13 of 18 test functions fail. TASK-3733 test 12 of 12, test_sat_rest_contract_1496.py 17 of 17. Logs: OTGW-field-data/test-logs/task-3782-beta825/. Compatibility: in 179 version tags settings.ini always holds these 40 settings as plain integers.

Two second readings. The first found the cut-off JSON body; the second found that a body without its closing quote would switch SAT off, repaired and tested. Not done yet: build for the ESP32, the wide test run on the combined tip, a run on a unit.
<!-- SECTION:NOTES:END -->

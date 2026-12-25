---
id: TASK-3856
title: >-
  The outside temperature of the weather service stays "valid" after the fetches
  stop, and the web page keeps showing it as current
status: To Do
assignee: []
created_date: '2026-12-25T11:28:31Z'
updated_date: '2026-12-25T11:43:01Z'
field_updated_at:
  content: '2026-12-25T11:43:01.619Z'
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
- [ ] #1 A test with fetches that stop for more than 1 hour is red on the old code and green on the new code: GET /api/v2/sat/weather no longer says that the value is valid
- [ ] #2 The web page then no longer shows or records the old weather value as current, and uses the outside temperature of the boiler (MsgID 27) when there is one. The firmware test is red on the old code. The page test shows that MsgID 27 fills the value after valid turns false (green on old and new page).
- [ ] #3 After the next good fetch the value is valid again and the page shows it, without a restart of the gateway or a reload of the page
- [ ] #4 How often the gateway asks the weather service does not change, neither for the first tries nor for the normal interval; shown by a test
- [ ] #5 What SAT uses as outside temperature does not change; the existing tests of that choice are green
- [ ] #6 Every other place that reads bValid is checked (debug text, "needs setup", device info, SAT simulation, the MQTT values); the notes say for each one whether it changes and why
- [ ] #7 docs/api says what valid and age_seconds mean
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 12:28, coordinator: implementer otgw-dev-2, the part in the web page by agreement with otgw-webui. Build number 905.

Criterion 2 changed. Robert, interactive in the coordinator session, 2026-12-25 (passed on at 12:43): "Ja, aanpassen (Recommended)". Old text: "The web page then no longer shows or records the old weather value as current, and uses the outside temperature of the boiler (MsgID 27) when there is one; a page test is red on the old page and green on the new one". Reason: the page already takes MsgID 27 as soon as valid turns false, so a page test cannot be red on the old page; the fault is in the firmware.
<!-- SECTION:NOTES:END -->

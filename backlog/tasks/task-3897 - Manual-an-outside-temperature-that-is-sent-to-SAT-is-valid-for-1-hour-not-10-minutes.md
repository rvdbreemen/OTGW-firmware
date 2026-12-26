---
id: TASK-3897
title: >-
  Manual: an outside temperature that is sent to SAT is valid for 1 hour, not 10
  minutes
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-26T11:50:52Z'
updated_date: '2026-12-26T11:51:39Z'
field_updated_at:
  status: '2026-12-26T11:51:39.557Z'
  content: '2026-12-26T11:51:37.339Z'
labels:
  - documentation
  - sat
milestone: 2.0.0
dependencies: []
references:
  - docs/manuals/en/ch05-sat-thermostat.md
  - docs/manuals/nl/h05-sat-thermostaat.md
priority: medium
ordinal: 3853000
workflow_history:
  - at: '2026-12-26T11:50:55Z'
    status: To Do
  - at: '2026-12-26T11:50:58Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T11:51:37Z'
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-26T11:51:39Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The manuals say that an outside temperature sent over MQTT or REST expires after 10 minutes, and that SAT then uses the value of the OpenTherm bus. The firmware does something else: the value is valid for 1 hour and goes before every other source as long as it is valid. After that SAT takes the outside temperature of OpenTherm (MsgID 27), then the weather service. The firmware is right (TASK-1501); the text is wrong.

The Home Assistant examples also send the outside temperature only when it changes. When it stays the same for an hour, SAT loses it.

Robert, by DM, 2026-12-26 12:41 (message 1586348272547663913): "Ja", on the question whether the manual may be corrected (valid for an hour, not 10 minutes).

Only documentation. The firmware does not change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The English and the Dutch manual, docs/MANUAL.md and docs/features/smart-autotune-thermostat.md say that the value is valid for 1 hour. No text says 10 minutes any more
- [x] #2 They give the order of the sources as the firmware uses it, also after the value has expired
- [x] #3 Every Home Assistant example that sends sat/outdoor_temp repeats the value every minute and stops when the sensor itself has reported nothing for an hour. The examples are valid YAML
- [x] #4 The text matches the code: tests/test_sat_outside_order.py passes
- [x] #5 python scripts/build_manual.py --check passes and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 12:46 otgw-docs, evidence:
#1 and #2: changed in chapters 4, 5 and 9 (English and Dutch), docs/MANUAL.md (built) and docs/features/smart-autotune-thermostat.md. A search for the outside temperature with 10 minutes in docs/MANUAL.md, docs/manuals, docs/features and docs/api finds nothing. The line about the weather service that is fetched again 10 minutes before the value of the boiler expires is another rule (TASK-2039) and stays.
#3: the five blocks with sat/outdoor_temp (docs/MANUAL.md, the feature page, English chapter 5, Dutch chapters 4 and 5) load as YAML and have the repeat and the condition.
#4: tests/test_sat_outside_order.py: OK.
#5: build_manual.py --check: docs/MANUAL.md matches the chapters. evaluate.py --quick: 123 checks, 113 passed, 0 failed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The manuals now say what the firmware does: an outside temperature sent to SAT is valid for 1 hour and goes before every other source; after that SAT takes MsgID 27, then the weather service.
#1, #2: chapters 4, 5 and 9 in English and Dutch, docs/MANUAL.md and the SAT feature page; no text says 10 minutes any more.
#3: every example with sat/outdoor_temp repeats the value every minute and stops when the sensor is silent for an hour; the blocks load as YAML.
#4: tests/test_sat_outside_order.py OK.
#5: build_manual.py --check OK, evaluate.py --quick 0 failed.
Not tested: the examples were not run in a real Home Assistant.
<!-- SECTION:FINAL_SUMMARY:END -->

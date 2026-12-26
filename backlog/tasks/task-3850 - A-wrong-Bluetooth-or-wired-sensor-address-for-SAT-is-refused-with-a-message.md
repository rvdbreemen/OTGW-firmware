---
id: TASK-3850
title: A wrong Bluetooth or wired sensor address for SAT is refused with a message
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-25T07:23:21Z'
updated_date: '2026-12-26T02:32:39Z'
field_updated_at:
  status: '2026-12-26T02:32:39.816Z'
  content: '2026-12-26T02:32:39.816Z'
labels:
  - sat
  - ble
milestone: 2.0.0
dependencies: []
references:
  - ADR-178
priority: low
ordinal: 3806000
workflow_history:
  - at: '2026-12-25T07:23:23Z'
    status: To Do
  - at: '2026-12-26T02:32:39Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A user can type the address of the Bluetooth room sensor (SATblemac). The firmware copies that text without checking it. The four sensors of the averaged room temperature (SATsensorarea0 to 3) have the same fault. Those four can also hold a wired sensor, so a check for Bluetooth only would refuse them.

Robert, interactive, 2026-12-25, about 08:00: "In 2.0.0". The four sensors of the average were added by the coordinator at 08:05: same fault, same rules.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A wrong address for the Bluetooth room sensor (SATblemac) is refused with a message and the current value stays; an empty text still clears the choice
- [ ] #2 A wrong address for a sensor of the averaged room temperature (SATsensorarea0 to 3) that comes in through the general settings route or updateSetting() is refused and the current value stays; REST answers 400 with a message (host test on the real code, red on the old code)
- [ ] #3 These four settings still take a Bluetooth address, the 16 hex digits of a DS18B20 (ADR-178) and an empty text
- [ ] #4 An address that is already in settings.ini is taken as it is (also for SATblemac)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
One check of the address text for SATblemac and SATsensorarea0 to 3 in the settings route and updateSetting(): Bluetooth address, 16 hex digits or empty; readSettings() takes what is in the file.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Landed as beta.937. Red on the old code, 10 of 10 on the new code; test_settings_whole_number_3782 18 of 18 and test_settings_decimal_comma_3733 12 of 12. A first ESP32 build failed because PlatformIO makes no prototype for a function with a three-word return type; the prototype of sensorAddressError() is in OTGW-firmware.h. Evidence OTGW-field-data/_evidence/task-3850/.
<!-- SECTION:NOTES:END -->

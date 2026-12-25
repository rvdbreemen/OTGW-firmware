---
id: TASK-3864
title: A Bluetooth sensor shows 0 % battery before its first battery message
status: To Do
assignee: []
created_date: '2026-12-25T17:23:44Z'
updated_date: '2026-12-25T22:32:23Z'
field_updated_at:
  content: '2026-12-25T22:32:23.253Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3820000
workflow_history:
  - at: '2026-12-25T17:23:47Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Some Bluetooth sensors send their temperature, humidity and battery in separate messages. Until the first message with a battery level, the gateway gives 0 % for that sensor, also to Home Assistant. A user can think that the battery is empty.

This is the start fault of TASK-3858 (temperature) and TASK-3863 (humidity), for the battery. Found by otgw-dev-2 by reading the code, not reproduced and not seen in the field.

Robert, interactive in the coordinator session, 2026-12-25 18:23: "In 2.0.0 (Recommended)".

What the code of dev fd29512e9 does (SATble.ino, read again by otgw-docs, not run):
- The battery level of every sensor is zero after a start of the gateway, and again when a new sensor gets a place in the list (line 585).
- A message only writes the battery level when it holds one (line 594).
- REST (lines 1061 and 1152), MQTT (lines 969 and 1029) and remote telemetry (line 866) give the stored level, so also the zero that no sensor ever sent.

Limits: only the time before the first battery message. After that the last level stays, however old it is: a battery empties slowly, so there is no limit of 5 minutes as for the temperature and the humidity.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Until a battery level was decoded, a Bluetooth sensor has no battery level: REST, MQTT (so also Home Assistant) and remote telemetry give none instead of 0; a test on the real code is red on the old code and green on the fix
- [ ] #2 The same holds after a restart of the gateway for a sensor that was already in the list, and for a new sensor
- [ ] #3 After the first battery message the last level stays, also when no new battery message comes for more than 5 minutes while the sensor still sends other values; shown by a test
- [ ] #4 A real battery level of 0 % that the sensor sends is still given; shown by a test
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 18:24, coordinator: implementer otgw-dev-2, build 923, after TASK-3863 (build 922), which changes the same lines.

The web page does not show the battery of a Bluetooth sensor (no use of the field in v2.js of fd29512e9), so no criterion asks for the page.

2026-12-25 otgw-docs, bench output of otgw-bench-63 opened, no criterion ticked. 2.0.0-beta.895 gives battery 0 over REST for a sensor that was not heard yet, 83 times. 2.0.0-beta.923+6454054 leaves the battery level out for such a sensor, and the 3 sensors that were heard give it. This was after a restart, for a sensor already in the list. Not shown: a new sensor, a level that stays for more than 5 minutes, a real 0 %, MQTT and remote telemetry. Original OTGW with an S3 module and PSRAM, 1 run per build: a restart, then the Bluetooth list over REST every 3 s for 150 s, 50 samples and 0 errors per build. Evidence: OTGW-field-data/bench-63/923/part1.out (895), ble_923.out and criteria.md, ledger line of 23:31. When this note was written, the commit of 923 was not on dev.
<!-- SECTION:NOTES:END -->

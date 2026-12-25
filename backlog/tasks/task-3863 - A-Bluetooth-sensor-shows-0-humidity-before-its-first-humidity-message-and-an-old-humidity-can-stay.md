---
id: TASK-3863
title: >-
  A Bluetooth sensor shows 0 % humidity before its first humidity message, and
  an old humidity can stay
status: To Do
assignee: []
created_date: '2026-12-25T17:08:42Z'
updated_date: '2026-12-25T17:24:07Z'
field_updated_at:
  content: '2026-12-25T17:24:07.731Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3819000
workflow_history:
  - at: '2026-12-25T17:08:45Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Some Bluetooth sensors send their temperature, humidity and battery in separate messages. Until the first message with a humidity, the gateway shows 0 % for that sensor. When the humidity messages stop and the temperature messages go on, the last humidity stays on screen as if it were new.

This is the fault of TASK-3858 (temperature), for the humidity. Found by otgw-architect by reading the code, not reproduced and not seen in the field.

Robert, interactive in the coordinator session, 2026-12-25 18:06: "In 2.0.0 vóór RC3" (the advice was 2.0.1).

What the code of dev acf835417 does (SATble.ino, read again by otgw-docs, not run):
- The humidity of every sensor is zero after a start of the gateway, and again when a new sensor gets a place in the list (line 585).
- A message only writes the humidity when it holds one (line 590). It then also keeps the time (iHumidityMs, line 592), but nothing in the firmware reads that time.
- MQTT (lines 967 and 1028) and remote telemetry (line 866) give the stored humidity as long as the sensor sent any message in the last 5 minutes. REST gives it always (lines 1059 and 1151); its field "valid" says only whether the sensor sent any message in that time.

What it can do: a wrong humidity on the web page, in Home Assistant and in remote telemetry. SAT does not control on humidity (docs/api/MQTT.md, line 419), so the heating is not affected.

Limits: humidity only. The battery value also starts at zero; that is not part of this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Until a humidity was decoded, a Bluetooth sensor has no humidity: REST, MQTT and remote telemetry give none instead of 0, and the web page shows none; a test on the real code is red on the old code and green on the fix
- [ ] #2 A humidity has its own age: when it is more than 5 minutes old it is no longer given as a current value, also when the sensor goes on sending temperature or battery; a test on the real code is red on the old code and green on the fix
- [ ] #3 The first message without a humidity, from a sensor that was silent for more than 5 minutes, does not bring the old humidity back; shown by a test
- [ ] #4 A real humidity of 0 % that the sensor sends is still shown; shown by a test
- [ ] #5 The temperature and the battery of a sensor without a humidity are still shown and used as before
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 18:08, coordinator: implementer otgw-dev-2, build 922, before RC3. The repair of TASK-3858 (build 917) changes the same lines, so this one goes on top of it. The limit of 5 minutes in criteria 2 and 3 is the one the code already uses for a silent sensor (BLE_STALE_MS) and the one of TASK-3858.

2026-12-25 18:24: the start value of the battery, left out here, is TASK-3864 (build 923).

2026-12-25 otgw-docs, for the implementer: the list of Bluetooth sensors on the web page (v2.js:6790 to 6795 of fd29512e9) checks only whether "temp" and "hum" are there at all. When REST sends null, that code gives "null°" and "0%" (tried with the same expression in Node). So leave the field out, or change the page too.
<!-- SECTION:NOTES:END -->

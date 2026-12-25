---
id: TASK-3858
title: >-
  A Bluetooth sensor reports a valid 0.0 C before its first temperature advert,
  and SAT can use it as room temperature
status: To Do
assignee: []
created_date: '2026-12-25T13:14:15Z'
updated_date: '2026-12-25T17:24:06Z'
field_updated_at:
  content: '2026-12-25T17:24:06.100Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3814000
workflow_history:
  - at: '2026-12-25T13:14:21Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Some Bluetooth sensors send their temperature, humidity and battery in separate messages. When the first message after a start of the gateway holds no temperature, the gateway shows 0.0 C for that sensor and treats it as a good value.

Found by otgw-ux-designer by reading the code, not reproduced and not seen in the field.

Robert, interactive in the coordinator session, 2026-12-25 14:11: "Ja, in RC3 (Recommended)".

What the code of dev 578457a81 does (SATble.ino, read again by otgw-docs, not run):
- The values of every sensor are zero after a start of the gateway (line 101), and again when a new sensor gets a place in the list (line 585).
- A message only writes the values that it holds (line 589), but always writes the time of the last message.
- The check on the temperature is "is it a number" (line 872). 0.0 is a number, so the areas of SAT get it (line 876).
- For the sensor that the user chose for SAT, 0.0 is taken over and marked as valid (lines 925 to 929). SAT then reads it as room temperature (satTryRoomSource).
- The web page, MQTT and remote telemetry get the same 0.0.

What it can do: until the first message with a temperature, SAT can take the room for 0 C and ask for too much heat. That is a conclusion from the code; how long it lasts depends on the sensor.

Limits: only the time before the first temperature. SAT keeps its order of sources: without a valid Bluetooth value it takes the next one.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Until a temperature was decoded, a Bluetooth sensor has no temperature and is not valid: SAT does not use it as room temperature and no area gets a value from it; a test on the real code is red on the old code and green on the fix
- [ ] #2 The same holds after a restart of the gateway, for a sensor that was already in the list, and for a new sensor
- [ ] #3 REST, MQTT and remote telemetry then give no temperature for that sensor instead of 0.0, and the web page shows that there is no temperature yet
- [ ] #4 Humidity and battery are still shown as soon as they were decoded, also without a temperature
- [ ] #5 A real temperature of 0.0 C that the sensor sends is still used and shown; shown by a test
- [ ] #6 A temperature has its own age: messages with only humidity or battery do not keep an old temperature valid, and a sensor that was silent for more than 5 minutes does not get its old temperature back with its first message without a temperature; a test on the real code is red on the old code and green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 14:12, coordinator: implementer otgw-dev-2, in RC3.

For the implementer, seen while reading and not part of the criteria: a message without a temperature also renews the time of the last message. A sensor that goes on sending humidity but no temperature keeps its old temperature "fresh". Report to the coordinator whether that is a fault of its own.

Criterion #6 is added. Robert, interactive in the coordinator session, 2026-12-25 14:18, on taking this along: "Ja, meenemen". It replaces the earlier note that called this "not part of the criteria", and the Limits line that says it is only about the time before the first temperature.

Read in SATble.ino on 0bfa6821c, not run: every message renews the time of the last message, also one without a temperature (line 596). After 5 minutes of silence only that time is cleared, the old temperature stays (lines 854 to 858). So the next message without a temperature makes the old value look new. For the chosen sensor that time also becomes the age of the temperature (line 930).

2026-12-25 otgw-docs, for the implementer: the list of Bluetooth sensors on the web page (v2.js:6790 to 6795 of fd29512e9) checks only whether "temp" and "hum" are there at all. When REST sends null, that code gives "null°" and "0%" (tried with the same expression in Node). So leave the field out, or change the page too.
<!-- SECTION:NOTES:END -->

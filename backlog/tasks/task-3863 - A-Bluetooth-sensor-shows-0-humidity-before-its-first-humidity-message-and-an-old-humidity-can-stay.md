---
id: TASK-3863
title: >-
  A Bluetooth sensor shows 0 % humidity before its first humidity message, and
  an old humidity can stay
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-25T17:08:42Z'
updated_date: '2026-12-26T07:35:52Z'
field_updated_at:
  status: '2026-12-26T07:35:52.919Z'
  assignee: '2026-12-26T00:23:02.624Z'
  content: '2026-12-26T07:35:52.919Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3819000
workflow_history:
  - at: '2026-12-25T17:08:45Z'
    status: To Do
  - at: '2026-12-26T00:23:02Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-26T07:35:52Z'
    from: In Progress
    status: Done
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
- [x] #1 Until a humidity was decoded, a Bluetooth sensor has no humidity: REST, MQTT and remote telemetry give none instead of 0, and the web page shows none; a test on the real code is red on the old code and green on the fix
- [x] #2 A humidity has its own age: when it is more than 5 minutes old it is no longer given as a current value, also when the sensor goes on sending temperature or battery; a test on the real code is red on the old code and green on the fix
- [x] #3 The first message without a humidity, from a sensor that was silent for more than 5 minutes, does not bring the old humidity back; shown by a test
- [x] #4 A real humidity of 0 % that the sensor sends is still shown; shown by a test
- [x] #5 The temperature and the battery of a sensor without a humidity are still shown and used as before
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 18:08, coordinator: implementer otgw-dev-2, build 922, before RC3. The repair of TASK-3858 (build 917) changes the same lines, so this one goes on top of it. The limit of 5 minutes in criteria 2 and 3 is the one the code already uses for a silent sensor (BLE_STALE_MS) and the one of TASK-3858.

2026-12-25 18:24: the start value of the battery, left out here, is TASK-3864 (build 923).

2026-12-25 otgw-docs, for the implementer: the list of Bluetooth sensors on the web page (v2.js:6790 to 6795 of fd29512e9) checks only whether "temp" and "hum" are there at all. When REST sends null, that code gives "null°" and "0%" (tried with the same expression in Node). So leave the field out, or change the page too.

2026-12-25 otgw-docs, bench output of otgw-bench-63 opened, no criterion ticked. 2.0.0-beta.895 gives humidity 0 over REST for a sensor that was not heard yet, 83 times. 2.0.0-beta.923+6454054 leaves the humidity out for such a sensor, and the 3 sensors that were heard give it. Not shown: the 5 minute limit, a real 0 %, a sensor without a humidity that does send other values, MQTT, remote telemetry and the web page. Original OTGW with an S3 module and PSRAM, 1 run per build: a restart, then the Bluetooth list over REST every 3 s for 150 s, 50 samples and 0 errors per build. Evidence: OTGW-field-data/bench-63/923/part1.out (895), ble_923.out and criteria.md, ledger line of 23:31. When this note was written, the commit of 923 was not on dev.

2026-12-26 otgw-docs, evidence opened and read. On dev in 9269159ce (beta.922). #1 to #5: tests/test_ble_no_humidity_3863.py on the real code, old code 4 of 5 red, new code 5 of 5 green. It checks REST, MQTT and remote telemetry, the limit of 5 minutes, the first message after a silence, a real 0 %, and that temperature and battery go on. Web page (#1, #4): tests/webui/ble-no-temperature-yet.test.mjs shows no humidity when there is none, and 0% for a real 0. Run again on dev ecde73f20: green (OTGW-field-data/_evidence/docs-landing-ecde73f20/). Evidence: OTGW-field-data/_evidence/task-3863/. The limit of 5 minutes was not tested on a unit.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A Bluetooth sensor without a humidity of the last 5 minutes gives none, instead of 0 % or an old value. On dev in 9269159ce (beta.922).

#1 to #5: tests/test_ble_no_humidity_3863.py on the real code, 4 of 5 red on the old code, 5 of 5 green on the fix: REST, MQTT and remote telemetry, the limit of 5 minutes, the first message after a silence, a real 0 %, and temperature and battery that go on.
#1 and #4, web page: tests/webui/ble-no-temperature-yet.test.mjs.
Evidence: OTGW-field-data/_evidence/task-3863/.

Bench, Original OTGW with an S3 module, beta.923: a sensor that was not heard yet has no humidity over REST and no MQTT message; beta.895 gave 0 over REST (build ledger of beta.923, 23:31 and 23:41).
Docs: CHANGELOG, docs/api and the manual.
Definition of done, checked 2026-12-26: evaluate.py --quick 0 failed; test_evaluate.py 86, test_build.py 16 and test_rtc_layout_check.py 17 tests OK, 1 skipped (OTGW-field-data/_evidence/docs-landing-2a1e22fd4/). Built in 2.0.0-beta.934+888ed60; the host test round of that build is green.

Not tested on a unit: the limit of 5 minutes, a real 0 %, and remote telemetry.
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-3858
title: >-
  A Bluetooth sensor reports a valid 0.0 C before its first temperature advert,
  and SAT can use it as room temperature
status: In Review
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-25T13:14:15Z'
updated_date: '2026-12-31T00:02:00Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3814000
field_updated_at:
  status: '2026-12-27T08:07:34.278Z'
  assignee: '2026-12-26T00:22:58.448Z'
  content: '2026-12-30T23:59:02.398Z'
workflow_history:
  - at: '2026-12-25T13:14:21Z'
    status: To Do
  - at: '2026-12-26T00:22:58Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 5, 6]}
  - at: '2026-12-26T01:52:57Z'
    checked: {ac: [3]}
  - at: '2026-12-27T08:04:55Z'
    checked: {ac: [4]}
  - at: '2026-12-27T08:07:34Z'
    from: In Progress
    status: In Review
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
- [x] #1 Until a temperature was decoded, a Bluetooth sensor has no temperature and is not valid: SAT does not use it as room temperature and no area gets a value from it; a test on the real code is red on the old code and green on the fix
- [x] #2 The same holds after a restart of the gateway, for a sensor that was already in the list, and for a new sensor
- [x] #3 REST, MQTT and remote telemetry then give no temperature for that sensor instead of 0.0, and the web page shows that there is no temperature yet
- [x] #4 Humidity and battery are shown in the sensor list and on the MQTT topics of the sensor itself as soon as they were decoded, also without a temperature. The SAT topics and SAT status fields for them wait until there is a temperature
- [x] #5 A real temperature of 0.0 C that the sensor sends is still used and shown; shown by a test
- [x] #6 A temperature has its own age: messages with only humidity or battery do not keep an old temperature valid, and a sensor that was silent for more than 5 minutes does not get its old temperature back with its first message without a temperature; a test on the real code is red on the old code and green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 14:12, coordinator: implementer otgw-dev-2, in RC3.

For the implementer, seen while reading and not part of the criteria: a message without a temperature also renews the time of the last message. A sensor that goes on sending humidity but no temperature keeps its old temperature "fresh". Report to the coordinator whether that is a fault of its own.

Criterion #6 is added. Robert, interactive in the coordinator session, 2026-12-25 14:18, on taking this along: "Ja, meenemen". It replaces the earlier note that called this "not part of the criteria", and the Limits line that says it is only about the time before the first temperature.

Read in SATble.ino on 0bfa6821c, not run: every message renews the time of the last message, also one without a temperature (line 596). After 5 minutes of silence only that time is cleared, the old temperature stays (lines 854 to 858). So the next message without a temperature makes the old value look new. For the chosen sensor that time also becomes the age of the temperature (line 930).

2026-12-25 otgw-docs, for the implementer: the list of Bluetooth sensors on the web page (v2.js:6790 to 6795 of fd29512e9) checks only whether "temp" and "hum" are there at all. When REST sends null, that code gives "null°" and "0%" (tried with the same expression in Node). So leave the field out, or change the page too.

2026-12-25 otgw-docs, bench output of otgw-bench-63 opened, no criterion ticked. 2.0.0-beta.895 gives temperature 0 over REST for a sensor that was in the list and not heard yet, 83 times. 2.0.0-beta.923+6454054 leaves the temperature out for such a sensor, and the 3 sensors that were heard give it. On 895 the sensor was marked not valid each time, so this run does not show the valid 0.0 C of the title. Also not shown: SAT or an area that uses a false value, a sensor with only some of its values, the 5 minute limit, a real 0.0 C, MQTT, remote telemetry and the web page. Original OTGW with an S3 module and PSRAM, 1 run per build: a restart, then the Bluetooth list over REST every 3 s for 150 s, 50 samples and 0 errors per build. Evidence: OTGW-field-data/bench-63/923/part1.out (895), ble_923.out and criteria.md, ledger line of 23:31. When this note was written, the commit of 923 was not on dev.

2026-12-25 otgw-docs, second bench run of otgw-bench-63, output opened, #3 not ticked. 2.0.0-beta.923+6454054, Original OTGW with an S3 module and PSRAM, 23:36 to 23:41, 1 run, the chosen sensor not heard since the restart. MQTT, until 255 s after the restart: no temperature, humidity or battery topic for that sensor, so no 0. This is no proof of old against new: the code of 895 would not have sent them here either. Web page, Settings, Sensors: no 0 any more; with the answer of 895 made in the browser the same row shows 0 degrees and 0 %. Open for #3: with no value at all the row stays empty, and the criterion asks that the page shows that there is no temperature yet; with only a humidity the row shows a dash. Whether an empty row is enough is not decided. Remote telemetry and MQTT for a sensor that sends only part of its values were not checked. Evidence: OTGW-field-data/bench-63/3858ac3/run.out and criteria.md, ledger line of 23:41.

2026-12-26 otgw-docs, evidence opened and read. On dev in cd5ece478 (beta.917). #1, #2, #5 and #6: tests/test_ble_no_temperature_3858.py on the real code, old code 6 of 7 red, new code 7 of 7 green: no temperature for SAT or an area before the first one, for a new sensor and for a known one after a restart; a real 0.0 C counts; the temperature ends after 5 minutes and does not come back after a silence. Run again on dev ecde73f20: green (OTGW-field-data/_evidence/docs-landing-ecde73f20/). Evidence: OTGW-field-data/_evidence/task-3858/.

#3 stays open until beta.934: on the web page a sensor without any value still has an empty row. #4 stays open: the test shows the humidity without a temperature, it does not check the battery level in that case.

2026-12-26 otgw-docs, evidence opened and read. #3: on dev in 888ed6024 (beta.934). REST, MQTT and remote telemetry: tests/test_ble_no_temperature_3858.py, old code red, new code green. Web page: tests/webui/ble-no-temperature-yet.test.mjs is red on the old page (the row of a sensor without any value was empty) and green on the new one (a dash). Evidence: OTGW-field-data/_evidence/task-3858-934/. The dash was seen in the browser test only: the OTGW32 that ran beta.934 has no Bluetooth sensor, and the unit with sensors ran beta.923, where the row was empty. #4 stays open.

2026-12-26 otgw-docs, for otgw-bench-63, evidence opened and read, no tick changed. #3, web page, on an Original OTGW with an S3 module, 2.0.0-beta.934+888ed60: the chosen Bluetooth sensor has no value yet and its row shows a dash; on beta.923 that row was empty. The three sensors that are heard show their values. Controls in the browser on the same page: the made-up answer of beta.895 shows 0 degrees and 0 %, and with only a humidity the row shows a dash and 55.5 %. MQTT: see the note of beta.923. Remote telemetry was not checked. Not a part of #3: the page shows a temperature of the gateway unrounded, for example 21.610001 degrees. Evidence: OTGW-field-data/bench-63/934/page_ble.out, ledger of beta.934, line of 08:40.

#4 stays open, 2026-12-27 (otgw-dev-2): a test for a battery level and a humidity without any temperature is ready, commit c0b1b5488, local, not on dev. The sensor list (REST) and the topics of the sensor itself show both at once; red on five wrong versions, green on the real code (OTGW-field-data/_evidence/task-3858-battery/red.out). Not so for the topics sat/ble_battery and sat/ble_humidity and the fields ble_battery and ble_humidity in the SAT status: these wait until there is a temperature (SATble.ino:991-996 and 1083-1088).

Robert, interactive in the coordinator session, 2026-12-27, 08:57, asked which criterion texts may follow what the code does: "3858: alleen de sensor". The option said: battery and humidity at once in the sensor list and MQTT; the SAT fields wait for a temperature. Old text of #4: "Humidity and battery are still shown as soon as they were decoded, also without a temperature" Not ticked yet: the test that shows the battery level without a temperature (commit c0b1b5488) is not on dev.

2026-12-27 otgw-docs: #4 ticked with the text approved by Robert. The test is on dev in 1ab43d639: a battery level first and a humidity 5 seconds later, without any temperature, both show in the sensor list and on the topics of the sensor itself. Red on five wrong versions (OTGW-field-data/_evidence/task-3858-battery/red.out); run again on 1ab43d639: green (on_dev_1ab43d639.out). That the SAT topics and the SAT status fields wait for a temperature was read in SATble.ino, not tested. Not shown on a unit.

2026-12-27 otgw-docs: In Review on the word of the coordinator (09:09). All criteria are ticked and the code is in RC4 (2.0.0-beta.1017, build 322dde9). Missing for Done: a signal from the field that is read back, for a Bluetooth sensor that sends humidity or battery before its first temperature.

2026-12-31 00:56, Claude-dev-2: stays In Review. All criteria are ticked on host tests; on a unit only the web page part of #3 was seen. The code is in v2.0.2, first public in 2.0.0-beta.934. Missing for Done: a signal, read back from 2.0.2 or later, of a Bluetooth sensor that sends humidity or battery before its first temperature, with no 0.0 C for that sensor in the recording, the sensor list or MQTT. A bench run with such a sensor would do as well. Nobody reads field signals for this task at the moment: TASK-3482 is Done and does not name it.

2026-12-31 00:01 field signal owner: coordinator + OMP-BlueFlame; Claude-dev-2 closes the task when the signal arrives.
<!-- SECTION:NOTES:END -->

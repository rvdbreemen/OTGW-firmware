---
id: TASK-3771
title: >-
  SAT: an external room temperature (MQTT or REST) is valid for 5 minutes, was 6
  hours
status: In Review
assignee:
  - '@lane-1x'
created_date: '2026-12-23T17:43:24Z'
updated_date: '2026-12-25T10:32:37Z'
field_updated_at:
  status: '2026-12-25T10:32:37.324Z'
  assignee: '2026-12-24T12:44:51.719Z'
  content: '2026-12-25T10:32:37.324Z'
labels:
  - sat
  - firmware
  - webui
milestone: 2.0.0
dependencies: []
priority: high
type: enhancement
ordinal: 3730000
workflow_history:
  - at: '2026-12-23T17:44:14Z'
    status: To Do
  - at: '2026-12-24T12:44:51Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T21:09:25Z'
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]}
  - at: '2026-12-25T10:32:37Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23. 18:38: "Nee, de kamertemperatuur via REST moet ook maar een geldigheid van 5 minuten kennen." 18:39: "En datzelfde geldt voor de kamertemperatuur via MQTT trouwens, ook een geldigheid van 5 minuten." 18:42: "3. ja, 2.0.0 je moet er taken van mkaen voor 5 minnuten ...". Today iSensorMaxAgeS defaults to 21600 s (SATtypes.h:638), used for the external room temperature (SATcontrol.ino:2935) and the PV surplus (SATcontrol.ino:3619). The thermostat and BLE already use 5 minutes (SATcontrol.ino:153-154). docs/MANUAL.md:1675 and :2171 already say 5 minutes. Migration of the stored 6 h and the PV surplus were told to Robert as the way of working; Robert did not object or name them. Sergeant D gets a notice before the build; register entry 27 left the stale time open.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The default of satsensormaxage is 300 s, and an external room temperature older than 300 s is not used by SAT or by the frost guard, for MQTT and for REST; a host test is red on the old code and green on the fix
- [x] #2 A stored value of exactly 21600 becomes 300 once at the update, any other stored value stays, and a 21600 that the user sets afterwards stays; shown by a test
- [x] #3 A value that is repeated unchanged within 5 minutes stays valid
- [x] #4 The web page says that the external room temperature is too old when it has expired
- [x] #5 Settings help, manual, MQTT and REST docs and the release notes say 5 minutes and tell the user to repeat the value, with a Home Assistant example
- [x] #6 Robert's decision is in the SAT register and Sergeant D has had the notice before the build
- [x] #7 The PV surplus input keeps 6 hours and has its own limit, separate from satsensormaxage; a test shows both
- [x] #8 On the OTGW32 the gateway stops using a room temperature from the MQTT room temperature topic for MsgID 24 when it is older than 5 minutes, in the same way as RT=0: a connected thermostat's own value goes to the boiler again, and without a thermostat nothing is sent for MsgID 24. A value set with RT= stays until RT=0, also after an earlier MQTT value (the last sender counts). MsgID 16 is not changed. A host test is red on the old code and green on the fix.
- [x] #9 When the user switches off the source of the last valid room temperature (the external value or the Bluetooth sensor) while the frost guard heats, the guard stops at once instead of after 6 hours. Another choice of room source or of Bluetooth sensor is not "switched off". A host test is red on the old code and green on the fix.
- [x] #10 On the OTGW32 a retained MQTT room temperature for MsgID 24 changes nothing: not the value in use, not its 5 minutes, not a value set with RT=. A message without the retained flag works as before, and so does room_setpoint. A host test is red on the old code and green on the fix.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive, 2026-12-23 19:10, on converting the stored 6 hours and on the solar surplus: "Alleen kamertemperatuur". So the room temperature gets 5 minutes with the conversion of a stored 21600, and the PV surplus keeps 6 hours with its own limit.

2026-12-24: AC8 is new. Robert, interactive in the coordinator session between 10:05 and 10:13 on 2026-12-24: "Ja, ook 5 minuten (Recommended)". Today there is no time limit on this path (read by lane-1x: OTDirect.ino:3610-3612 and 660-661). Open question to Robert: what the boiler gets after the 5 minutes.

2026-12-24: AC8 has a new text; it replaces the one of earlier this morning and answers the open question of that note. Robert, interactive in the coordinator session between 10:15 and 10:17: "A: stoppen (Recommended)" and "Ja, tot RT=0 (Recommended)". There is no REST route of its own for MsgID 24 (reading of lane-1x at 5e07b5a9e: otdMqttSetRoomTemp() is called only from MQTT). Without a thermostat the boiler probably goes on with the last value; that is an assumption and belongs in docs/api/MQTT.md. Sending INVALID-DATA to the boiler (option B) is not built now. Old text: On the OTGW32 a room temperature that came over MQTT or REST is no longer passed on to the boiler (MsgID 24) as a current value when it is older than 5 minutes; the room setpoint (MsgID 16) is not changed; a host test is red on the old code and green on the fix

Picked up by lane-1x as beta.842, on dev b5e5f3d4a. Order: failing host tests for AC1, AC2, AC7 and AC8, then code, web text and docs. No build before the notice to Sergeant D is out (AC6); the coordinator arranges it.

From the coordinator, 2026-12-24 15:51: this task also builds the rule of ADR-379 point 8 (the first part of criterion 8 of TASK-3772): a frost guard that is on goes on for at most 6 hours after the last valid room temperature. Reason: with a room temperature valid for 5 minutes, the present code would end the guard after 5 minutes in the cold (found by lane-1x in satFrostGuardStep). Order of work, chosen by the coordinator; the behaviour is Robert's decision of 2026-12-23 (ADR-379, accepted 19:18).

From the coordinator, 2026-12-24 15:54: for the frost guard an external room temperature counts for 5 minutes, also when SATsensormaxage is longer (ADR-379 point 4). TASK-3771 builds this together with the 6 hours of point 8. The code is written, not compiled and not tested.

From lane-1x, 2026-12-24 16:58. Home Assistant example, question of the coordinator: a room that keeps the same temperature for an hour stops the repeat when the sensor has no `force_update`.

1. What SAT does then. Five minutes after the last message the external value ends. SAT takes the next source with a valid reading, in the order chosen BLE sensor, areas, thermostat (MsgID 24). With no source left it heats on the heating curve alone; it does not stop. The frost guard does not start without a valid reading; a guard that is already on goes on for at most 6 hours after the last message. Source: satGetRoomTemp() and satFrostRoomTemp() in SATcontrol.ino, read, not measured.

2. The totals for a dead sensor of which Home Assistant keeps the last number, counted from the last real reading. The repeat adds up to one minute.

| Limit in the example | SAT uses the old value until | Frost guard can start on it until | A guard that is on ends at the latest after |
|---|---|---|---|
| 1 hour | 1 h 05 min | 1 h 05 min | 7 hours |
| 3 hours | 3 h 05 min | 3 h 05 min | 9 hours |
| 6 hours | 6 h 05 min | 6 h 05 min | 12 hours |

With 3 hours the guard still always ends. The price is for SAT: more than 3 hours on an old value.

3. `force_update: true` can stand in the sensor. Home Assistant documents it for the MQTT sensor, default false. That helps people who define the sensor themselves. A sensor that another program announces to Home Assistant has it only when that program sends it.

Advice: keep 1 hour in the example, with `force_update: true` as the first remedy and 3 hours named as the choice for people who cannot set it. Reason: Robert chose 5 minutes because hours on an old value was too long, and a lost value has a mild effect (point 1). The manuals (English and Dutch) and the feature page say this now. The example was not run in Home Assistant.

Sources: home-assistant.io, state_object, mqtt ("The last reported state attribute") and sensor.mqtt (`force_update`), read through Context7 on 2026-12-24.

AC9 is new. Robert, interactive in the coordinator session, read back 16:47 on 2026-12-24: "Meteen stoppen", on the question what the frost guard does when the user switches the external or the Bluetooth room sensor off while the guard heats. ADR-396 has this rule. The note of 15:51 above ("at most 6 hours") is about a temperature that stops coming in; it does not hold for a source that the user switches off.

AC10 is new. Robert, interactive in the coordinator session, 20:09 on 2026-12-24, on the question about a retained otgw32/room_temp: "Ja, negeren (Recommended)". After a restart the boiler gets no room temperature over this topic until the next live value. SAT has its own topic and keeps using a retained value for 5 minutes, as it does now. A retained room_setpoint keeps working on purpose, because it is a choice of the user and not a measurement.

From lane-1x, 2026-12-24: committed as beta.871. Host tests only; nothing was built for a unit and nothing ran on one.

AC1, AC2, AC3, AC7, AC8: tests/test_room_temp_five_minutes_3771.py, 33 tests green. AC4: tests/webui/sat-external-room-old-3771.test.mjs green. On the final code, on top of TASK-3813 and TASK-3807, the list of 49 test files around this change is green (logs in OTGW-field-data/_evidence/task-3771_2026-12-24/, one test in tests/test_otd_gateway_alt_slots.py is skipped). Two files (tests/test_sat_frost_guard.py, tests/test_settings_whole_number_3782.py) needed a repair of the test: another way to write the same line, and one more whole-number setting (41 instead of 40). Both were red again on a deliberate fault.

AC9: Loop.test_a_sensor_that_is_switched_off_ends_the_guard_at_once in the same file. On the code before the change exactly the four cases "switched off" were red. The cases that must go on (another room source, another BLE sensor, another source with a valid reading) are in the same test; they were red on a copy in which a choice counts as switched off.

AC10: tests/test_otgw32_room_text_3808.py, through the real onMqttMessage() and the otgw32 branch: test_a_retained_room_temperature_is_ignored_after_every_reconnect and test_a_live_room_temperature_works_before_and_after_a_retained_one were red on the code before the change, green after it. That the MQTT library reads the flag from the message was read in the code; no broker was in the test.

AC5: settings help, manual (English and Dutch), MQTT.md, openapi.yaml, the changelog and the release text say 5 minutes and tell the user to repeat the value; the Home Assistant example was not run in Home Assistant. AC6: SAT register entry 698; the notice to Sergeant D: https://discord.com/channels/812969634638725140/1105556725714649128/1585641045360902165

Limits of the tests. REST and live MQTT share one call in the test. The 49 day fault (an old reading that counts as new when millis() wraps) was only shown in a first version of this change, not in a released build. What a boiler does when the gateway stops sending MsgID 24 was not checked.

Bench check for the build with this change: a retained external room temperature of 5.9 on the SAT topic, no thermostat, SAT off, then a restart of the gateway. The frost guard must stay off.

2026-12-24 lane-1x: One test in the list of 49 files is skipped, so it does not count as green: test_S1_standalone_identical_to_reference in tests/test_otd_gateway_alt_slots.py. It compares the output of OTDirect.ino with that of a reference version, and it needs the environment variable OTGW_OTD_REF with the path of that reference file. The variable was not set in this run. The other 13 tests in that file are green. Evidence: OTGW-field-data/_evidence/task-3771_2026-12-24/list_49_files_on_beta871.log

The bench request is OTGW-field-data/_comms/bench-request-871-3771.md, with the limits written before any run.

Correction on AC9: "the code before the change" is an earlier version of this same change, with the hold of up to 6 hours and without the check on the switch. It is not a released build. In beta.861 and older there is no hold: there the guard already stops at once when the external sensor is switched off (read in the code by otgw-bench-tester and lane-1x, not measured).
The red side of AC9 was run again on 2026-12-24 at 22:39: 506e79425 with only the immediate stop taken out. Red in exactly the four cases "switched off", all other tests of the 33 green. Log: OTGW-field-data/_evidence/task-3771_2026-12-24/ac9_red_871_without_the_immediate_stop.log

2026-12-25 otgw-bench-63, unit .63 (Original OTGW with S3 module), 2.0.0-beta.883+240132f, files in OTGW-field-data/bench-63/883/: parts A to D PASS. Old side on 2.0.0-beta.861+a71e7f4: retained 5.9 and a restart put the frost guard on after 69 s. New build: off in 38 of 38 readings, and in the same run a live 5.0 put it on within 3.0 s. Expired between 291 and 301 s after the value. Guard off 4.0 s after the sensor was switched off. Files: r3771_old861.out, r3771_new883.out.

Static RAM: Robert, interactive in the coordinator session, 2026-12-25 00:54, on the candidate 2.0.0-beta.883 that uses 64 B more than the baseline of 224184 B: "Ja, 64 bytes erbij (Recommended)". The new baseline is 224248 B; the ceiling of 241843 B stays.

2026-12-25 otgw-bench-tester, unit .76 (OTGW32 without PSRAM, no boiler, no thermostat), 2.0.0-beta.883+240132f, files in OTGW-field-data/bench-76/2026-12-25/883/. Parts A, B, C and E PASS. A: guard on 1.1 s after a live 5.0; expired at 301.0 s, no change before 290 s; guard on in 66 of 66 readings after that. B: guard off 3.5 s after the external sensor was switched off. C: a retained 5.9 and a restart leave the guard off in 19 of 19 readings; the same script on 2.0.0-beta.861 gave it on in 19 of 19. E (otgw32/room_temp): a live 20.75 goes out as MsgID 24; it is too old after 300.6 and 300.5 s; a retained 5.9 is ignored after an MQTT reconnect. Limits: only what the gateway sends was seen; the log line for a retained value was seen on a reconnect, not right after a restart; A, B and E were not run on an old build.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: e22202f3b, made as 2.0.0-beta.871.

2026-12-25 11:32, coordinator: to In Review. Every criterion is ticked; the task waits for a field signal of 2.0.0-beta.883.
<!-- SECTION:NOTES:END -->

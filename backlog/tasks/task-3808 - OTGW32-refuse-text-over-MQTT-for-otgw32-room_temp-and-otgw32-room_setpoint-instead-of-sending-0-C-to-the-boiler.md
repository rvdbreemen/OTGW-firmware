---
id: TASK-3808
title: >-
  OTGW32: refuse text over MQTT for otgw32/room_temp and otgw32/room_setpoint
  instead of sending 0 C to the boiler
status: Done
assignee:
  - '@lane-1x'
created_date: '2026-12-24T08:18:29Z'
updated_date: '2026-12-24T12:44:49Z'
field_updated_at:
  status: '2026-12-24T12:42:53.777Z'
  content: '2026-12-24T12:44:49.919Z'
labels:
  - otdirect
  - mqtt
  - bug
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3764000
workflow_history:
  - at: '2026-12-24T08:18:30Z'
    status: To Do
  - at: '2026-12-24T12:42:52Z'
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-24T12:42:53Z'
    from: To Do
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
MQTT set/<id>/otgw32/room_temp and room_setpoint convert the message with atof() before any check (MQTTstuff.ino:1034 at 55ce1c423). A text such as "unavailable", which Home Assistant can send when a sensor drops out, or an empty message becomes 0. The only check behind it is -40 to 127 (OTDirect.ino:3330 and 3337), so 0 passes. It is queued for the boiler as room temperature (MsgID 24) or room setpoint (MsgID 16). "20,5" becomes 20. OT-Direct only.

Evidence: code read by lane-1x and by The Boss at 55ce1c423; not run. No user has reported it.

Robert, interactive in the coordinator session, answer received 08:49 on 2026-12-24: "Ja, in 2.0.0, hoog (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 "unavailable", an empty message, "nan", "20,5" and "20.5abc" queue nothing for the boiler and change no stored room value, for both commands.
- [x] #2 "20.5" and "-3" are queued as before, for both commands.
- [x] #3 A refused message gives one debug line that names the command.
- [x] #4 A test on the real code is red on the old code and green on the fix.
- [x] #5 docs/api/MQTT.md says which values are accepted.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
beta.835 (lane-1x, 2026-12-24): mqttPayloadNumber() in MQTTstuff.ino accepts the message for otgw32/room_temp and otgw32/room_setpoint only when the whole text is one finite number; white space around it is allowed. Anything else is ignored with the debug line 'OTGW32: <command> ignored, not one number'. The value that was sent before stays in force, for the room setpoint shown by the test. Behaviour change: '20,5' was read as 20 and '21.5 °C' as 21.5, both are ignored now. Test tests/test_otgw32_room_text_3808.py on the real code: on beta.813 3 of 5 tests fail ('unavailable' queues 0 for MsgID 24 and MsgID 16), with the change 5 of 5 pass. Logs: OTGW-field-data/test-logs/task-3808-beta835. docs/api/MQTT.md and CHANGELOG.md changed. Not done: a build for the ESP32 and a run on a unit. The 5 minute limit for the room temperature is not part of this change, it goes with TASK-3771.

Bench on an OTGW32, 2.0.0-beta.835+eab8669 (2026-12-24, ledger line of 13:06): for otgw32/room_temp and otgw32/room_setpoint the message 20.5 is written to the boiler as MsgID 24 and MsgID 16 with 20.50; the message "unavailable" is refused with the debug line, and no MsgID 24 or 16 with value 0 followed in 40 s. No restart, no crash log.

AC1, room temperature (otgw-docs, read in the code of beta.835): the host test looks at the queue for the boiler only, not at the value that was sent before. By reading: MQTTstuff.ino:1070 refuses the message before otdMqttSetRoomTemp() is called, and that call is the only way from this MQTT command to the queue and to the value the gateway keeps passing on. So a refused message cannot change it.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A message that is not one number no longer becomes a room temperature of 0 C for the boiler; it is ignored and the value sent before stays in force. Commit eab86695c, public in 2.0.0-beta.835 (RC2).

AC1: tests/test_otgw32_room_text_3808.py on the real code, test_text_queues_nothing_and_stores_nothing: 18 texts, the five of the criterion included, for both commands. test_text_does_not_replace_the_setpoint_that_was_sent_before shows that the stored setpoint stays.
AC2: test_a_number_is_queued_as_before: 11 numbers, "20.5" and "-3" included, for both commands.
AC3: test_the_debug_line_names_the_command.
AC4: on beta.813 3 of 5 tests fail (39 sub-cases; "unavailable" queues 0 for MsgID 24 and 16); on eab86695c 5 of 5 pass (OTGW-field-data/test-logs/task-3808-beta835 and _evidence/rc2-full/result.txt, 11:26).
AC5: docs/api/MQTT.md, below the table of the OTGW32 commands: one number from -40 to 127, a point as decimal separator, no unit.
Bench on an OTGW32: PASS for 20.5 and for "unavailable", both commands (ledger 2.0.0-beta.835+eab8669, 13:06).

Behaviour change: "20,5" was read as 20 and "21.5 °C" as 21.5; both are ignored now.
Not tested on a gateway: the other texts of AC1 (host test only).
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-3808
title: >-
  OTGW32: refuse text over MQTT for otgw32/room_temp and otgw32/room_setpoint
  instead of sending 0 C to the boiler
status: To Do
assignee:
  - '@lane-1x'
created_date: '2026-12-24T08:18:29Z'
updated_date: '2026-12-24T10:19:16Z'
field_updated_at:
  content: '2026-12-24T10:19:16.999Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
MQTT set/<id>/otgw32/room_temp and room_setpoint convert the message with atof() before any check (MQTTstuff.ino:1034 at 55ce1c423). A text such as "unavailable", which Home Assistant can send when a sensor drops out, or an empty message becomes 0. The only check behind it is -40 to 127 (OTDirect.ino:3330 and 3337), so 0 passes. It is queued for the boiler as room temperature (MsgID 24) or room setpoint (MsgID 16). "20,5" becomes 20. OT-Direct only.

Evidence: code read by lane-1x and by The Boss at 55ce1c423; not run. No user has reported it.

Robert, interactive in the coordinator session, answer received 08:49 on 2026-12-24: "Ja, in 2.0.0, hoog (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 "unavailable", an empty message, "nan", "20,5" and "20.5abc" queue nothing for the boiler and change no stored room value, for both commands.
- [ ] #2 "20.5" and "-3" are queued as before, for both commands.
- [ ] #3 A refused message gives one debug line that names the command.
- [ ] #4 A test on the real code is red on the old code and green on the fix.
- [ ] #5 docs/api/MQTT.md says which values are accepted.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
beta.835 (lane-1x, 2026-12-24): mqttPayloadNumber() in MQTTstuff.ino accepts the message for otgw32/room_temp and otgw32/room_setpoint only when the whole text is one finite number; white space around it is allowed. Anything else is ignored with the debug line 'OTGW32: <command> ignored, not one number'. The value that was sent before stays in force, for the room setpoint shown by the test. Behaviour change: '20,5' was read as 20 and '21.5 °C' as 21.5, both are ignored now. Test tests/test_otgw32_room_text_3808.py on the real code: on beta.813 3 of 5 tests fail ('unavailable' queues 0 for MsgID 24 and MsgID 16), with the change 5 of 5 pass. Logs: OTGW-field-data/test-logs/task-3808-beta835. docs/api/MQTT.md and CHANGELOG.md changed. Not done: a build for the ESP32 and a run on a unit. The 5 minute limit for the room temperature is not part of this change, it goes with TASK-3771.
<!-- SECTION:NOTES:END -->

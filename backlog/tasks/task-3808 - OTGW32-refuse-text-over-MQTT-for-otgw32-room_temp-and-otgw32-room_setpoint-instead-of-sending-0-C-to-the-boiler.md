---
id: TASK-3808
title: >-
  OTGW32: refuse text over MQTT for otgw32/room_temp and otgw32/room_setpoint
  instead of sending 0 C to the boiler
status: To Do
assignee:
  - '@lane-1x'
created_date: '2026-12-24T08:18:29Z'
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

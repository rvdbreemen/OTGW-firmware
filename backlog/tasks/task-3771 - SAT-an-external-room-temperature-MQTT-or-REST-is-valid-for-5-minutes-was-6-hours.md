---
id: TASK-3771
title: >-
  SAT: an external room temperature (MQTT or REST) is valid for 5 minutes, was 6
  hours
status: In Progress
assignee:
  - '@lane-1x'
created_date: '2026-12-23T17:43:24Z'
updated_date: '2026-12-24T12:44:51Z'
field_updated_at:
  content: '2026-12-24T12:44:51.719Z'
  status: '2026-12-24T12:44:51.719Z'
  assignee: '2026-12-24T12:44:51.719Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23. 18:38: "Nee, de kamertemperatuur via REST moet ook maar een geldigheid van 5 minuten kennen." 18:39: "En datzelfde geldt voor de kamertemperatuur via MQTT trouwens, ook een geldigheid van 5 minuten." 18:42: "3. ja, 2.0.0 je moet er taken van mkaen voor 5 minnuten ...". Today iSensorMaxAgeS defaults to 21600 s (SATtypes.h:638), used for the external room temperature (SATcontrol.ino:2935) and the PV surplus (SATcontrol.ino:3619). The thermostat and BLE already use 5 minutes (SATcontrol.ino:153-154). docs/MANUAL.md:1675 and :2171 already say 5 minutes. Migration of the stored 6 h and the PV surplus were told to Robert as the way of working; Robert did not object or name them. Sergeant D gets a notice before the build; register entry 27 left the stale time open.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The default of satsensormaxage is 300 s, and an external room temperature older than 300 s is not used by SAT or by the frost guard, for MQTT and for REST; a host test is red on the old code and green on the fix
- [ ] #2 A stored value of exactly 21600 becomes 300 once at the update, any other stored value stays, and a 21600 that the user sets afterwards stays; shown by a test
- [ ] #3 A value that is repeated unchanged within 5 minutes stays valid
- [ ] #4 The web page says that the external room temperature is too old when it has expired
- [ ] #5 Settings help, manual, MQTT and REST docs and the release notes say 5 minutes and tell the user to repeat the value, with a Home Assistant example
- [ ] #6 Robert's decision is in the SAT register and Sergeant D has had the notice before the build
- [ ] #7 The PV surplus input keeps 6 hours and has its own limit, separate from satsensormaxage; a test shows both
- [ ] #8 On the OTGW32 the gateway stops using a room temperature from the MQTT room temperature topic for MsgID 24 when it is older than 5 minutes, in the same way as RT=0: a connected thermostat's own value goes to the boiler again, and without a thermostat nothing is sent for MsgID 24. A value set with RT= stays until RT=0, also after an earlier MQTT value (the last sender counts). MsgID 16 is not changed. A host test is red on the old code and green on the fix.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive, 2026-12-23 19:10, on converting the stored 6 hours and on the solar surplus: "Alleen kamertemperatuur". So the room temperature gets 5 minutes with the conversion of a stored 21600, and the PV surplus keeps 6 hours with its own limit.

2026-12-24: AC8 is new. Robert, interactive in the coordinator session between 10:05 and 10:13 on 2026-12-24: "Ja, ook 5 minuten (Recommended)". Today there is no time limit on this path (read by lane-1x: OTDirect.ino:3610-3612 and 660-661). Open question to Robert: what the boiler gets after the 5 minutes.

2026-12-24: AC8 has a new text; it replaces the one of earlier this morning and answers the open question of that note. Robert, interactive in the coordinator session between 10:15 and 10:17: "A: stoppen (Recommended)" and "Ja, tot RT=0 (Recommended)". There is no REST route of its own for MsgID 24 (reading of lane-1x at 5e07b5a9e: otdMqttSetRoomTemp() is called only from MQTT). Without a thermostat the boiler probably goes on with the last value; that is an assumption and belongs in docs/api/MQTT.md. Sending INVALID-DATA to the boiler (option B) is not built now. Old text: On the OTGW32 a room temperature that came over MQTT or REST is no longer passed on to the boiler (MsgID 24) as a current value when it is older than 5 minutes; the room setpoint (MsgID 16) is not changed; a host test is red on the old code and green on the fix

Picked up by lane-1x as beta.842, on dev b5e5f3d4a. Order: failing host tests for AC1, AC2, AC7 and AC8, then code, web text and docs. No build before the notice to Sergeant D is out (AC6); the coordinator arranges it.
<!-- SECTION:NOTES:END -->

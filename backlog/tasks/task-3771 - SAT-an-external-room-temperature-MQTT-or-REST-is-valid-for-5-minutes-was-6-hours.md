---
id: TASK-3771
title: >-
  SAT: an external room temperature (MQTT or REST) is valid for 5 minutes, was 6
  hours
status: In Progress
assignee:
  - '@lane-1x'
created_date: '2026-12-23T17:43:24Z'
updated_date: '2026-12-24T18:40:32Z'
field_updated_at:
  status: '2026-12-24T12:44:51.719Z'
  assignee: '2026-12-24T12:44:51.719Z'
  content: '2026-12-24T18:40:32.909Z'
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
- [ ] #9 When the user switches off the source of the last valid room temperature (the external value or the Bluetooth sensor) while the frost guard heats, the guard stops at once instead of after 6 hours. Another choice of room source or of Bluetooth sensor is not "switched off". A host test is red on the old code and green on the fix.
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
<!-- SECTION:NOTES:END -->

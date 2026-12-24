---
id: "ADR-396"
title: "The solar surplus has its own time limit and an external room temperature is valid for 5 minutes (amends ADR-110)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-110"
topics:
  - "sat"
  - "stale inputs"
aliases:
  - "sensor max age"
  - "surplus max age"
components:
  - "SAT room source"
  - "SAT PV boost"
symbols:
  - "iSensorMaxAgeS"
  - "iPvSurplusMaxAgeS"
  - "satFrostRoomSourceOff"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-396 The solar surplus has its own time limit and an external room temperature is valid for 5 minutes (amends ADR-110)

## Status

Accepted, 2026-12-24.

**Decision Maker:** User: Robert van den Breemen (the limits); Agent: Claude (the one-time change of stored values).

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (lane-1x)"
    reason: "Initial proposal for TASK-3771; decision 3 of ADR-110 no longer describes the code"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive in the coordinator session, passed on by the coordinator 2026-12-24 15:50. 23 Dec 18:38: 'Nee, de kamertemperatuur via REST moet ook maar een geldigheid van 5 minuten kennen.' 23 Dec 18:39: 'En datzelfde geldt voor de kamertemperatuur via MQTT trouwens, ook een geldigheid van 5 minuten.' 23 Dec, later: 'Alleen kamertemperatuur' (option text: the solar surplus keeps 6 hours and gets its own setting, a stored 6 hours is converted). 24 Dec, for the OTGW32: 'Ja, ook 5 minuten (Recommended)', 'A: stoppen (Recommended)', 'Ja, tot RT=0 (Recommended)'. Acceptance, 24 Dec, in advance and without reading this text: 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' The coordinator read the text and agreed, 2026-12-24 15:51"
    changed_via: adr-kit lifecycle
```

## Context

SAT (Smart Autotune Thermostat, the heating control in this firmware) takes two values that a user's home automation sends over MQTT (Message Queuing Telemetry Transport) or REST: a room temperature and the surplus of the solar panels (PV, photovoltaic). A value that is not repeated must stop counting at some moment.

Decision 3 of ADR-110 gave both one limit, the setting `SATsensormaxage`, 6 hours by default. It rejected a second limit as extra work for the user without a clear benefit, and it left room for a limit per input later.

Six hours is too long for a room temperature. When a sensor stops, SAT heats on an old value for the rest of the day, and the frost protection uses the same value. A room temperature from a Bluetooth sensor or from the thermostat already ends after 5 minutes.

On 2026-12-23 Robert decided that a room temperature over REST and over MQTT is valid for 5 minutes as well (register entry 698). Asked which values this covers, he chose "Alleen kamertemperatuur"; the text of that option said that the solar surplus keeps 6 hours and gets its own setting.

## Decision

An external room temperature is valid for 5 minutes by default (`SATsensormaxage`, 300 s), and the solar surplus has its own setting `SATpvsurplusmaxage`, 6 hours by default (21600 s).

- Both can be set from 60 to 86400 s.
- At the update a stored `SATsensormaxage` of 21600, the old default, becomes 300 once. Any other stored value stays, because the user chose it.
- The solar surplus takes the value that the unit had until then.
- The key `SATpvsurplusmaxage` in `settings.ini` marks that this change was made. A 21600 that the user sets later stays.
- The SAT page tells the user when the room temperature is too old (`external_temp_expired` in `sat/status`).

**The OTGW32 and the boiler.** On the OTGW32 a room temperature over MQTT (`otgw32/room_temp`) also goes to the boiler, as OpenTherm message 24. That value is valid for 5 minutes too, a fixed time. After that the gateway stops with it, the same as with the command `RT=0`: the value of a connected thermostat goes to the boiler again, and without a thermostat the gateway sends none. A value set with `RT=` stays until `RT=0`. The last one sent counts. TASK-3771 builds this as well.

**The frost guard.** The frost guard does not start on a room temperature older than 5 minutes, for the external value also when `SATsensormaxage` is longer (ADR-379 point 4). A guard that is already heating goes on for at most 6 hours after the last valid reading, as ADR-379 decided; TASK-3771 builds that part, and the warning on the page comes with TASK-3772.

**A room sensor that the user switches off.** The guard is heating and the user switches off the external room temperature (`satexternaltemp`) or Bluetooth (`satbleenable`). Robert van den Breemen decided on 2026-12-24: "Meteen stoppen" (stop at once). This limits ADR-379 point 8: the 6 hours stay for a sensor that falls silent by itself. The gateway sends `CS=0` at the next evaluation, so within 5 seconds.

Three edges are a reading of that decision by the agents, not Robert's words:

- When another source still has a valid reading, the guard goes on with that one, by the normal rules.
- Only the source of the last valid reading counts. In the 6 hours after a Bluetooth reading, switching the external sensor off changes nothing, and the reverse.
- Removing the chosen Bluetooth sensor, or choosing another room source, is not "switched off". Robert was not asked about that, so the 6 hours stay.

**A retained MQTT message.** After a reconnect the broker sends a retained room temperature again, and it does not say how old the value is. SAT uses it for 5 minutes, as before (Robert, 2026-12-24: "Ja, zoals nu"). The frost guard does not: it keeps its own copy of the external value and time, and only a live message writes that copy (REST, or MQTT without the retained flag). So a retained value cannot start the guard, make it last longer or hide a live reading. A retained 7 °C or more does not end a guard that is on either.

**A retained room temperature for the boiler.** The gateway ignores a retained `otgw32/room_temp` completely (Robert van den Breemen, interactive, 2026-12-24 20:09: "Ja, negeren (Recommended)"). Otherwise the boiler would get an old value for 5 minutes after every reconnect, also when the sensor has been silent for days. Ignoring means that nothing changes: the value in use, its 5 minutes and a value set with `RT=` all stay as they are. Only the copy that the broker sends after a new subscription carries the retained flag (MQTT 3.1.1, section 3.3.1, RETAIN; not tested against a broker). A new message arrives without it, also when the sender publishes it as retained, so such a sender keeps working and only the old copy is dropped. SAT still uses a retained value for 5 minutes, as above. A retained `otgw32/room_setpoint` is still used, on purpose: a setpoint is a choice of the user and does not go out of date the way a measurement does. This is a choice of the agents; Robert was asked only about the room temperature.

The other decisions of ADR-110 do not change.

## Alternatives Considered

### A. Keep one limit and lower it to 5 minutes

Rejected: the solar boost would then end 5 minutes after the last message. ADR-110 chose 6 hours so that a restart of the home automation does not end it.

### B. A fixed 5 minutes without a setting

As for the Bluetooth sensor. Rejected: the setting exists, and a user whose sensor sends less often can choose a longer time.

### C. Change every stored value to 300

Rejected: it would overwrite a time that a user chose.

### D. Do nothing

Rejected: heating for hours on the value of a sensor that stopped is what Robert wants to end.

## Consequences

**Benefits**

- SAT stops using an old external room temperature after 5 minutes instead of 6 hours, and the frost guard no longer starts on one.
- The solar boost works as before the update.

**Trade-offs**

- A sensor that sends only on a change loses its place while the room is steady. The user must let it repeat the value, for example every minute.
- One more setting.

**Risks and mitigations**

- *A user does not know that the value must be repeated.* The release text, the manual with a Home Assistant example, the help text of the setting and the message on the SAT page say so.
- *A boiler keeps using the last room temperature after the gateway stops.* OpenTherm has no message to take a value back. What boilers do was not checked. This is the same as with `RT=0` today.
- *Home automation repeats the last value of a dead sensor.* The gateway sees a live value every minute and cannot know. The example in the manual sends only while the sensor itself still reports.
- *A user had chosen 21600 on purpose.* The file does not show the difference with the default, so it becomes 300 once. The user can set it again.
- *A user goes back to an older version and then updates again.* The older version drops the new key, so the one-time change runs again: the surplus then takes the time of the room temperature. The user can set both again.

## Related Decisions

- ADR-110: the solar boost. This record amends its decision 3 and the consequence that both inputs share one limit.
- ADR-379: the frost guard. Points 4 (a reading counts for 5 minutes, for the external value) and 8 (6 hours) are built with this change. This record limits point 8: a sensor that the user switches off ends the guard at once.

## References

- TASK-3771.
- `src/OTGW-firmware/SATtypes.h`: both defaults. `src/OTGW-firmware/settingStuff.ino`: the block `[sat-roomage-migrate]`. `src/OTGW-firmware/SATcontrol.ino`: `satUpdatePvBoost()` and `satExternalTempExpired()`.
- `src/OTGW-firmware/OTDirect.ino`: the block `otdRoom24`.
- `tests/test_room_temp_five_minutes_3771.py`: both limits, the value for the boiler, the repeated value and the one-time change.

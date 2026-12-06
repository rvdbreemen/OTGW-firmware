---
id: "ADR-324"
title: "SAT removes the Thermal comfort model and its humidity input: setting, REST keys and MQTT topics are retired"
status: "Accepted"
date: "2026-12-06"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
topics:
  - "sat"
  - "thermal comfort"
  - "humidity"
  - "summer simmer index"
  - "settings"
  - "rest api"
  - "mqtt topics"
aliases:
  - "SATthermalcomfort"
  - "SAThumiditytimeout"
  - "sat/humidity"
  - "sat/thermal_comfort"
components:
  - "SATcontrol"
  - "settingStuff"
  - "restAPI"
  - "MQTTstuff"
symbols:
  - "satGetRoomTemp"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-324 SAT removes the Thermal comfort model and its humidity input: setting, REST keys and MQTT topics are retired

## Status

Accepted, 2026-12-06.

## Status History

```yaml
status_history:
  - date: 2026-12-04
    status: Proposed
    changed_by: Robert
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-06
    status: Accepted
    changed_by: "User: Robert van den Breemen (interactive, after 09:12)"
    reason: "Robert interactive (coordinator session, 2026-12-05 after 09:08, before 09:20): 'Ja, accepteren (Recommended)'; relayed by the coordinator 09:14 and 13:30. Mechanical fix on origin/dev as 57a734593."
    changed_via: adr-kit lifecycle
```

## Context

Until TASK-3180 the firmware could replace the room temperature that SAT regulates on with the Summer Simmer index of that temperature and an indoor humidity (`SATthermalcomfort`, default off). The index was computed in `satGetRoomTemp()` for the thermostat room source only (22.0 C at 70 % gave 26.9 C). The humidity came from an MQTT command `sat/humidity`, the REST route `POST /api/v2/sat/humidity` or the pinned BLE (Bluetooth Low Energy) room sensor, and a stale reading was dropped after `SAThumiditytimeout` (default 1800 s).

Sergeant D decided that SAT regulates on the measured room temperature and that humidity changes no control value (register entries 597 and 598, option A both). Robert set the scope (entry 600): remove the thermal comfort model and the humidity input; the summer cutoff and `sat/ble_humidity` stay. The setting, two REST settings keys, two status keys, an MQTT command and four MQTT topics are part of the public API that Home Assistant users and scripts can use, so removing them is a contract change that needs a record.

## Decision

SAT regulates on the measured room temperature in every path. The firmware drops the thermal comfort model and the humidity input together with their whole API surface:

- Settings: `SATthermalcomfort` and `SAThumiditytimeout` (settings.ini, `/api/v2/settings` keys `satthermalcomfort` and `sathumiditytimeout`, MQTT setting topics `sat/thermal_comfort/set` and `sat/humidity_timeout_s/set`). A stored value in an existing settings.ini is ignored on load and disappears at the next settings write.
- REST: `POST /api/v2/sat/humidity`, `settings.sat.thermal_comfort`, `settings.sat.humidity_timeout`, `state.sat.humidity`, `state.sat.humidity_valid`, and the status keys `humidity`, `humidity_valid`, `thermal_comfort`.
- MQTT: command `sat/humidity/set`; state topics `sat/humidity`, `sat/humidity_valid`, `sat/summer_simmer_index`, `sat/summer_simmer_perception`; setting topics `sat/thermal_comfort`, `sat/humidity_timeout_s`. The retained copies of these topics are emptied on boot through `kRetiredSatEntities` (lines marked RETIRED-SAT-ENTITY).
- Code: `satCalcSimmerIndex()`, `satSimmerPerception()`, `satHumidityFresh()`, `satHandleHumidity()`, `satNoteBleHumidity()` and the thermal comfort branch of `satGetRoomTemp()`.

Kept: the summer cutoff (`SATsummersimmer`, `sat/summer_simmer_enable`, threshold and minimum hours), `sat/ble_humidity` and the weather humidity, both display only.

Why this and not a smaller cut: the model had one consumer (the room temperature) and one input path; keeping the input without the model would leave an API that changes nothing, and keeping the model without a humidity source would make it dead code.

## Decision Contract

### Must

- `satGetRoomTemp()` returns the measured room temperature of its source; no humidity value changes it.
- A removed setting found in settings.ini is ignored without an error.
- Every removed retained MQTT topic has a RETIRED-SAT-ENTITY line so the broker copy is emptied.
- The summer cutoff keeps working unchanged.

### Must Not

- No new setting, REST key or MQTT topic that feeds humidity into a SAT control value without a new decision by Sergeant D.
- No silent re-introduction of a Summer Simmer index as a room temperature substitute.

### Exceptions

- None.

### Verification

- `tests/test_sat_thermal_comfort_removed_3180.py`: the real `satGetRoomTemp()` compiled on the host (22.0 C, 70 %, stored thermal comfort true: old code 26.9, now 22.0), a source check that the removed names are gone from the firmware, REST, MQTT, settings, web UI and debug dump, that the summer cutoff and `sat/ble_humidity` remain, and that the retired-entity lines exist.
- Bench: a unit with `SATthermalcomfort` true in settings.ini boots, the key is gone from `/api/v2/settings`, the retained `sat/thermal_comfort` is emptied, and a humidity push changes nothing.

## Alternatives Considered

- **Keep the model, default off (status quo).** Rejected: Sergeant D chose removal (entries 597, 598); the model needs a second sensor input and was never part of the SAT control design he described.
- **Remove the model but keep `sat/humidity` as a display value.** Rejected: an input that nothing reads is misleading; `sat/ble_humidity` already shows the BLE reading.
- **Keep the settings as accepted no-ops for one release.** Rejected: a setting that does nothing hides the removal from the people who set it; the release notes name the removal instead.

## Consequences

**Positive:**

- One room temperature for SAT control, which is what the field data and the register assume.
- Less code in the control path and less API surface to document and keep consistent (settings, REST, MQTT, web UI, debug dump).
- No flash or RAM (random-access memory) growth: the change only removes code.

**Negative:**

- Breaking API change for a client that posted `sat/humidity`, set `sat/thermal_comfort` or read the removed state keys. Mitigation: release-notes line naming every removed key and topic; the removed REST route answers as an unknown route and the MQTT command is ignored.
- A user who had thermal comfort on loses that behaviour silently at upgrade. Mitigation: the model was off by default and needed an indoor humidity source; the release notes say so.

## Open Questions

- None.

## Related Decisions

- **ADR-293 (SAT regulates on one primary room temperature source)**: complements it; the removed thermal comfort branch sat on top of that source order and no longer changes the value it returns.

## References

- TASK-3180 (this change), register entries 515, 597, 598, 600 (private register, by number only).
- `src/OTGW-firmware/SATcontrol.ino` `satGetRoomTemp()`; `src/OTGW-firmware/MQTTHaDiscovery.cpp` `kRetiredSatEntities`.
- `tests/test_sat_thermal_comfort_removed_3180.py`.

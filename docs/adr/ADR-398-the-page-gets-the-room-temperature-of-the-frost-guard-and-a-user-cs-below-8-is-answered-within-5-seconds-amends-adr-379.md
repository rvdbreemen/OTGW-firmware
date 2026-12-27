---
id: "ADR-398"
title: "The page gets the room temperature of the frost guard, and a user CS= below 8 is answered within 5 seconds (amends ADR-379)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-379"
topics:
  - "frost protection"
  - "rest api"
aliases:
  - "frost guard state fields"
components:
  - "SAT"
  - "frost guard"
symbols:
  - "satFrostGuardStateOf"
  - "satFrostRoomTemp"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-398 The page gets the room temperature of the frost guard, and a user CS= below 8 is answered within 5 seconds (amends ADR-379)

## Status

Accepted, 2026-12-24.

**Decision Maker:** Agent: Claude (lane-1x and the coordinator); the rules of the guard are Robert's, in ADR-379.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (lane-1x)"
    reason: "Details found while building TASK-3772 that ADR-379 does not settle; plan approved by the coordinator, 2026-12-24 16:18"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen (advance consent, applied by the coordinator)"
    reason: "Acceptance by Robert van den Breemen in advance and without reading this text, interactive in the coordinator session, 24 Dec: 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' otgw-architect approved the four decisions, 2026-12-24 19:09; the coordinator read context, decision and trade-offs and agreed, 2026-12-24 19:12. Nothing of TASK-3772 had been compiled or run at that moment"
    changed_via: adr-kit lifecycle
```

## Context

The frost guard asks the boiler for heat when the room is at 6.0 C or lower and nobody else asks for heat (ADR-379). Point 6 of that decision wants the page to show the room temperature of the guard and its source, and allows one new field in the REST (Representational State Transfer) interface, `frost_guard_state`. The existing room fields cannot be used for it: they hold what SAT (Smart Autotune Thermostat, the heating control in this firmware) chose, which can be another sensor or an average over areas.

Three more details were open. ADR-379 does not say which state the page gets while a connected thermostat asks for heat. And point 5 names only a user CS= (control setpoint command) below 8 that takes the place of the guard's CS=30; a CS=0 does the same, and the boiler then gets nothing from the guard until the next repeat, up to about 30 s. Point 4 lets the room temperature of the thermostat count (MsgID 24, the OpenTherm message with the room temperature), and does not say what to do with a thermostat that fills in 0.0 without a measurement. Nobody has reported such a thermostat to us; it is a precaution.

## Decision

`/api/v2/sat/status` gets two more read-only fields, a thermostat that asks for heat is not a reason for `off`, a user CS= below 8 (also CS=0) that takes the place of the guard's CS=30 is answered at the next evaluation, and a room temperature of exactly 0.0 from the thermostat is ignored.

1. **Fields.** `frost_guard_room_temp` is the room temperature the guard looks at, in C, or null. `frost_guard_room_temp_source` is `ble`, `external`, `thermostat` or `none`. Both come from the same evaluation as `frost_guard_state`.
2. **State while a thermostat asks for heat:** `ready` with a valid room temperature and `no_room_temp` without one. The guard is off then, but it can act as soon as the thermostat stops asking.
3. **A newer user CS= below 8, also CS=0.** When one came in after the last CS=30 and the guard still wants heat, it sends CS=30 and CH=1 (CH: central heating on) at its next evaluation. The guard evaluates every 5 s, so this happens at most once per 5 s, however many commands come in. When the command queue refuses one of the two, the guard sends both again at the evaluation after that. A CS= of 8 or higher still ends the guard for 130 s.
4. **Exactly 0.0 from the thermostat.** The guard ignores a MsgID 24 frame of the thermostat with the value 0.0. The frame changes nothing: a reading from before it stays valid for its 5 minutes. 0.1 and -0.1 count, and so does a 0.0 from the BLE (Bluetooth Low Energy) sensor, MQTT (Message Queuing Telemetry Transport) or REST.

## Alternatives Considered

### Alternative A: let the page use `room_temp` of SAT

No new field. Not chosen: with SAT on areas or on another sensor the page would name a temperature that the guard does not use.

### Alternative B: `off` while a thermostat asks for heat

Not chosen: a user with a thermostat and no usable room temperature would see "not active" while the house is being heated, and learns that frost protection is missing only when the thermostat stops asking.

### Alternative C: answer a user CS= in the next pass

Not chosen: a client that sends CS=0 in a loop would then make the gateway send in every pass. With the limit of 5 s that cannot happen.

### Alternative D: change nothing for CS=0

Not chosen: the boiler would stay without heat for up to about 30 s after each CS=0 while the page says that frost protection is on.

### Alternative E: let 0.0 from the thermostat count

Not chosen: a thermostat that fills in 0.0 would make the guard heat a warm house, without end, because no reading of 7 C ever comes.

### Alternative F: ignore a wider band around 0

Not chosen: 0.1 and -0.1 are temperatures that somebody measured, in a house that is freezing.

## Consequences

**Benefits**

- The page names the temperature that the guard really uses.
- A CS=0 of an automation stops the heat of the guard for about 5 s instead of about 30 s.
- A thermostat that sends 0.0 without a measurement does not start the guard in a warm house.

**Trade-offs**

- Two more fields in the status answer, and a few bytes of static RAM (random-access memory). The build gives the number (ADR-390).
- A user cannot switch the guard off with CS=0 or with a value below 8. That follows from ADR-379 point 5; a CS= of 8 or higher does.
- An automation that keeps sending CS=0 now makes the heat request to the boiler go off and on every few seconds, where it used to be off for up to 30 s. That is better for the house, but it is more switching for the boiler.
- The price of point 4: in a house where the thermostat is the only source and really reports exactly 0.0, the guard gets no new reading. It does not start on that value, for example after a restart of the gateway, until the thermostat reports another one. A room that cools down slowly passes 6.0 first, so the guard is normally on by then, and it goes on until 6 hours after the last reading that counts.

**Risks and mitigations**

- *Risk:* a client polls and compares the full list of fields. *Mitigation:* fields are only added, never renamed.
- *Risk:* a thermostat fills in another fixed value of 6.0 or lower without a measurement. The guard would then start in a warm house. *Mitigation:* none; no such thermostat is known, and the page names the temperature and its source.

## Related Decisions

- **ADR-379 (The frost guard also acts while a connected thermostat asks for no heat)**: this decision amends points 4, 5 and 6.
- **ADR-390**: the static RAM check of the build.

## References

- TASK-3772; the plan of lane-1x, approved by the coordinator on 2026-12-24; point 4 agreed with the coordinator on 2026-12-24, 19:00.
- `satFrostGuardService()`, `satFrostGuardStateOf()`, `satFrostRoomTemp()` and `satFrostOnThermostatFrame()` in `src/OTGW-firmware/SATcontrol.ino`.
- Host tests: `tests/test_sat_frost_guard.py`, `tests/test_sat_frost_thermostat_3772.py`, `tests/test_ot_frost_hook_3772.py`, `tests/webui/frost-protection-3772.test.mjs`.

## Enforcement

Guideline-level (ADR-080): no gate of its own. The host tests above check the four points.

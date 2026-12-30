---
id: "ADR-435"
title: "SAT gets its own thermostat card in Home Assistant next to the existing one (amends ADR-248)"
status: "Accepted"
date: "2026-12-30"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-248"
topics:
  - "home-assistant"
  - "mqtt"
  - "sat"
aliases:
  - "SAT Thermostat card"
  - "separate SAT climate entity"
components:
  - "MQTT discovery"
  - "SAT MQTT state"
symbols:
  - "streamClimateDiscovery"
  - "satPublishCoreState"
  - "satHandleEnabled"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-435 SAT gets its own thermostat card in Home Assistant next to the existing one (amends ADR-248)

## Status

Accepted, 2026-12-30.

## Status History

```yaml
status_history:
  - date: 2026-12-30
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-30
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, Discord DM 1587852167015043146, 2026-12-30T15:17:37Z: \"ADR-435 akkoord\", after interactive yes answers to the three open questions (passed on by OMP-Coordinator)"
    changed_via: adr-kit lifecycle
```

## Context

Terms: HA (Home Assistant), MQTT (the message protocol between the gateway and HA), SAT (Smart Autotune Thermostat, the heating control in the gateway), CH (central heating).

HA shows one thermostat card for the gateway. Its mode and action follow a connected thermostat (ADR-156), so both are Off when there is none. Since ADR-248 its target, room temperature and presets follow SAT while SAT is on. In a house with SAT and without a thermostat the card therefore shows Off while SAT heats the house (GitHub issue #755, v2.0.1).

Robert decided on 2026-12-30, each time interactive and passed on by OMP-Coordinator (local time):

- 16:03, "B": ADR-156 does not change, the existing card stays Off without a thermostat.
- 16:06, "Dan doen we B, een aparte SAT Thermostaat kaart. En dan staat de standaard Thermostaat kaart OFF."
- 16:13, "ja": the new card may switch SAT on and off.
- 16:14, "adr 435-punt 2: ja": everybody gets the card, also with SAT off.
- 16:15, "adr-435, punt 3; ja": the existing card keeps setting the target of SAT while SAT is on.

ADR-248 had rejected a second card, on the choice of Robert for the approach of Sergeant D (entries 351 to 353). That choice is changed by the decision of 16:06.

What the code does now (origin/dev 863939cf7):

- `sat/climate_target` is not always the target of SAT. While SAT is off it shows the setpoint of the thermostat, and a value sent to it goes to the thermostat as `TT=` (`_satClimateTargetCmd()`, `MQTTstuff.ino:691`).
- `sat/target` is always the target of SAT, as state and as command. Its regular publication is in `satPublishMQTT()` (`SATcontrol.ino:6340`), which stops at once while SAT is off.
- `sat/climate_current` has the same double meaning: while SAT is off it carries the room temperature of the thermostat. Without a thermostat there is none, nothing is published, and the retained last value stays on the card, however old (`SATcontrol.ino:6218`, `OTGW-Core.h:79`).
- `sat/room_temp` is always the room temperature of SAT, from its own source (`satGetRoomTemp()`, `SATcontrol.ino:3112`). It is published in `satPublishMQTT()` too (`:6435`).
- `sat/enabled` carries `true` or `false`, also while SAT is off (`satPublishCoreState()`, `SATcontrol.ino:6119`). A command on it switches SAT and clears a safety trip (`satHandleEnabled()`, `:4534`). HA already has a switch on this topic.
- After a safety trip `sat/enabled` stays `true` and `state.sat.bActive` becomes false (`:10044`).

## Decision

The gateway announces a second climate entity, "SAT Thermostat", that shows and sets SAT only, and the existing Thermostat card stays as it is.

**Decision Maker:** Robert van den Breemen, 2026-12-30, with the words above: a separate card for everybody that can switch SAT on and off, next to the existing one, which stays Off without a thermostat and keeps setting the target of SAT. The rest (topics, presets, the rule for the action) is a proposal by Agent: Claude (otgw-architect), with points of OMP-Coordinator and a review by Claude-dev.

| Part of the card | Source or destination |
|---|---|
| Discovery topic, `uniq_id` | `<HaPrefix>/climate/<node>/sat_thermostat/config`, `<node>-sat_thermostat` (the prefix of the SAT entities, the same on every board) |
| Target, shown and set | `sat/target` and `set/<node>/sat/target`, 5 to 30 C, steps of 0.5 |
| Room temperature | `sat/room_temp` |
| Mode, shown | `sat/enabled`: `true` is heat, `false` is off |
| Mode, set | `set/<node>/sat/enabled`: heat sends `true`, off sends `false` |
| Action | new topic `sat/hvac_action`: `off`, `idle` or `heating` |
| Presets | `sat/preset` and `set/<node>/sat/preset`, the same six as on the existing card |

1. **The action.** `off` while `state.sat.bActive` is false: SAT is off, tripped, or has handed the boiler back. Otherwise `heating` when the boiler reports CH active (the slave bit that ADR-156 uses), else `idle`. The flame is not used, because it also burns for hot water. In a SAT simulation the action follows the simulated boiler: `heating` while its flame is on and it makes no hot water. SAT sends nothing to the real boiler then, so the real CH bit would show the demand of somebody else.
2. **Three topics also while SAT is off.** `sat/target`, `sat/room_temp` and `sat/hvac_action` are published by the part that always runs (`satPublishCoreState()`). Otherwise the card keeps "heating" and an old room temperature after SAT is switched off, and does not show a target that was set while SAT was off.
3. **A trip is visible.** The card then shows mode heat with action off.
4. **Always announced**, on every gateway with SAT in the firmware, like the other SAT entities. A card that can switch SAT on has to be there while SAT is off.
5. **The existing card does not change:** same `uniq_id`, same discovery payload, same routing. While SAT is on, both cards set the same target.

## What this changes in ADR-248

- The rejection of "a separate SAT climate entity next to the existing one" no longer holds.
- The exception "switching SAT on or off from the card is out of scope" stays for the existing card and does not hold for the new one.

The rest of ADR-248 stays. ADR-156 does not change: its single entity and its "no mode command" are about the card of the thermostat.

## Decision Contract

### Must

- Take the target from `sat/target` and send it to `set/<node>/sat/target`.
- Take the room temperature from `sat/room_temp`.
- Publish `sat/target`, `sat/room_temp` and `sat/hvac_action` while SAT is off too, on change and with the usual repeat, and include them in `satRepublishCoreState()`. `sat/target` and `sat/hvac_action` are retained; `sat/room_temp` stays not retained, as it is now.
- Translate the mode in both directions with a template between `true`/`false` and heat/off.
- Publish the presets only together with their command topic, without `none` (ADR-248).

### Must Not

- Send `TT=` or any other command to the thermostat from the new card.
- Change the `uniq_id`, the discovery payload or the routing of the existing card.
- Use the flame of the real boiler for the action.
- Hide the card on `SATenabledonce`: that flag stays unset on a gateway that never heard a thermostat (`satEnabledOnceDecide()`, `SATcontrol.ino:2658`), which is the house this card is for.

### Exceptions

- When SAT has taken over after a loss of MQTT, `sat/enabled` can be `false` while SAT is active. The action then tells the truth. HA cannot see it during the loss itself.

### Verification

Guideline-level (ADR-080): no gate yet. The tests below become the gate. TASK-3968 holds the criteria:

- A host test on the real `streamClimateDiscovery()`: the fields of the table above, and the payload of the existing card unchanged, byte for byte.
- A host test on the publishers: SAT from on to off gives action `off`; a target set while SAT is off comes back on `sat/target`; hot water with the flame on is not `heating`; a trip gives action `off`.
- SAT off, no thermostat, and an external sensor that changes: `sat/room_temp` follows.
- In a simulation the action follows the simulated boiler, whatever the real CH bit says.
- A target sent from the new card while SAT is off puts nothing in the command queue.
- Home Assistant with a gateway without a thermostat, and one with: screenshots of both cards with SAT on and off.

## Alternatives Considered

- **Let the existing card follow SAT, also in mode and action.** One card, and the smallest change for the user. This is what the reporter of #755 suggested. Not chosen: Robert chose a separate card.
- **Leave it as it is and only explain it.** No firmware change. This was the first decision of that day. It leaves a user without a thermostat with a card that says Off while the house is heated.
- **Use `sat/climate_target` and `sat/climate_current` for the new card.** They exist and are published while SAT is off. Rejected: with SAT off the SAT card would show and change the setpoint of the thermostat, and without a thermostat it would keep an old room temperature.
- **Let `sat/climate_current` fall back to the source of SAT when there is no thermostat.** It also solves the old room temperature. Rejected: it changes what the existing card shows, and the new card would still depend on a topic with two meanings.
- **Announce the card only after SAT has been used.** Fewer cards for users without SAT. Rejected: the stored flag for it stays unset without a thermostat, and the card would be missing for whoever wants to switch SAT on with it.
- **A card that shows the mode but cannot set it.** No accidental switching. Not proposed: HA shows the mode buttons anyway, and they would do nothing.

## Consequences

**Benefits**

- A house with SAT and without a thermostat has a card that shows what SAT does.
- SAT can be switched, set and read from one card.
- Dashboards and automations on the existing card keep working.

**Trade-offs**

- There are two thermostat cards for one gateway. With a thermostat and SAT on, both show heat and set the same target. The manual has to say which one to use.
- A user who does not use SAT gets a card that is Off.
- One more state topic and one more discovery message. Two topics that were silent while SAT is off now keep going, so the SAT entities on them also get a value then.
- A target set on the card while SAT is off does not always last: with follow thermostat on, SAT takes over the setpoint of the thermostat when it is switched on (`bFollowAdoptPending`). That is how it works now; the manual names it.
- When every room sensor of SAT is lost, the card keeps the last room temperature. `sat/room_temp_lost` reports that loss while SAT is on.
- "SAT Thermostat" on the card cannot show cooling. SAT only heats.

**Risks and mitigations**

- *Risk:* an automation or voice command that switches off all climate entities now also switches SAT off, and that is stored. Without a thermostat nothing asks for heat after that. *Mitigation:* the manual and the release notes name it. The frost guard, when it is on, also works while SAT is off (`satFrostGuardService()`).
- *Risk:* heat on the card, also from an automation, clears a safety trip. *Mitigation:* the existing SAT switch in HA does the same, so this is not new. The manual names it.
- *Risk:* a user without SAT presses heat and SAT takes over the boiler. *Mitigation:* the name of the card says SAT, and off gives the boiler back.

## Open Questions

- [x] **May the card switch SAT on and off?** Yes. Robert, interactive, 2026-12-30 16:13, "ja". The price was named in the question: "switch off all thermostats" also switches SAT off, and heat clears a safety trip.
- [x] **Does everybody get the card, also users without SAT?** Yes. Robert, interactive, 2026-12-30 16:14, "adr 435-punt 2: ja".
- [x] **Does the existing card keep setting the target of SAT while SAT is on (ADR-248)?** Yes. Robert, interactive, 2026-12-30 16:15, "adr-435, punt 3; ja".

## Related Decisions

- **ADR-248**: amended, see above.
- **ADR-156**: unchanged. The action of the new card uses the same rule for heating.
- **ADR-179**: unchanged. While SAT is on, SAT owns the control setpoint.
- **ADR-101**: `sat/hvac_action` is one value per topic.
- **ADR-140**: the same single device in HA.
- **ADR-174**: the three topics join the republish when HA comes back.

## References

- GitHub issue #755, TASK-3951 (the first decision), TASK-3968 (this card), TASK-1979 (the existing card).
- SAT decision register, entries 351, 352 and 353.
- Home Assistant MQTT climate: https://www.home-assistant.io/integrations/climate.mqtt/

## Enforcement

Guideline-level (ADR-080): no gate yet, see Verification.

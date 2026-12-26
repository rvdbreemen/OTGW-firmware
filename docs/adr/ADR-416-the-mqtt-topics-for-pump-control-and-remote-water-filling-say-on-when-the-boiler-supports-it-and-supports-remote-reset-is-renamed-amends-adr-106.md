---
id: "ADR-416"
title: "The MQTT topics for pump control and remote water filling say ON when the boiler supports it, and supports_remote_reset is renamed (amends ADR-106)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-106"
topics:
  - "mqtt"
  - "home assistant"
  - "opentherm"
aliases:
  - "supports_pump_control"
  - "supports_remote_reset"
  - "supports_remote_water_filling"
  - "MsgID 3 bit 4 and bit 6"
components:
  - "MQTT topics of the boiler configuration (MsgID 3)"
symbols:
  - "print_slavememberid"
  - "bUseLegacyOtTopics"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-416 The MQTT topics for pump control and remote water filling say ON when the boiler supports it, and supports_remote_reset is renamed (amends ADR-106)

## Status

Accepted, 2026-12-26.

## Status History

```yaml
status_history:
  - date: 2026-12-26
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-26
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert decided the direction of both topics and the new name (2026-12-26 11:18 and 11:46). Accepted on Robert's advance approval, typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' (all ADRs you still want to put to me, I agree with in advance). The coordinator read the text on 2026-12-26; Robert did not read it"
    changed_via: adr-kit lifecycle
```

## Context

Terms: MQTT (Message Queuing Telemetry Transport); MsgID, the number of an OpenTherm message; SAT (Smart Autotune Thermostat), the heating control in the firmware.

A boiler tells in MsgID 3 what it can do, one bit per property. For most bits a 1 means yes. For two bits it is the other way round (OpenTherm specification v4.2, lines 1610 to 1616 of our copy):

| Bit | Property | 0 | 1 |
|---|---|---|---|
| 4 | Master low-off and pump control | allowed | not allowed |
| 6 | Remote water filling | available or unknown | not available |

The gateway publishes both with the names of ADR-105, which ADR-106 made the default: `supports_pump_control` for bit 4 and `supports_remote_reset` for bit 6. It sends ON when the bit is 1 (`OTGW-Core.ino:3441` and `:3443`). So both now say ON when the boiler does **not** support it.

The name `supports_remote_reset` does not fit bit 6 either. ADR-105 took it over because it assumed that Home Assistant reads it from the same bit. That is not so: there it comes from MsgID 5, bit 1, the reset of a fault from a distance (source of Home Assistant and of its library pyotgw, read on 2026-12-26). Our topic for that bit is `supports_lockout_reset`.

Robert decided this on 2026-12-26, typed in the coordinator session:

- At 11:18: "4.omkeren" (4. turn round), for both topics. The other option was to only describe it in the documentation, which was the advice, because the topics then stay like those in Home Assistant. At 11:22 Robert added that it has to be in release candidate 3.
- At 11:42, after the finding about the name: "5. Alleen supports pump control (volg advies)" (5. Only supports pump control, follow the advice).
- At 11:46, after the question which answer counts, with the new name as an option: "Hernoem en omkeer supports remote waterfilling." (Rename and turn round supports remote water filling.) This is the last word and replaces the answer of 11:42.

Line numbers are at origin/dev, in `src/OTGW-firmware/`.

## Decision

The topics for pump control and remote water filling say ON when their bit is 0, so that ON means supported, and `supports_remote_reset` gets the name `supports_remote_water_filling`.

**Decision Maker:** Robert van den Breemen, 2026-12-26 11:18 and 11:46, for points 1 and 2. Point 4, the old names, was not put to Robert: it is a proposal of Agent: Claude (otgw-dev-2), agreed by Agent: Claude (otgw-architect).

1. **Bit 4.** `supports_pump_control` is ON when the bit is 0 and OFF when it is 1.
2. **Bit 6.** The topic is now called `supports_remote_water_filling`. It is ON when the bit is 0 and OFF when it is 1. A boiler with OpenTherm 2.2 or older gives no information there and sends 0; ON then means "available or unknown".
3. **The old entity is cleaned up.** The gateway no longer publishes `supports_remote_reset` and empties what the broker kept of it: the announcement to Home Assistant and the value. The name does not come back for another bit.
4. **Old names, with `mqttuselegacyottopics` on.** `master_low_off_pump_control_function` and `remote_water_filling_function` keep the bit as it is: ON when the bit is 1. Those names and values are those of 1.x, and the setting exists to keep automations from 1.x working (ADR-106).
5. **Everything else stays.** `slave_configuration`, the whole byte, and the topics of the other bits do not change. SAT reads bit 4 itself, not from this topic, and does not change.

## Decision Contract

### Must

- Turn only bits 4 and 6 round, and only under their new names.
- Change the name and the direction of bit 6 in the same release, so that no version has one without the other.
- Empty the old announcement in both forms of the device layout, with and without the device in the name.
- Name the change in `docs/BREAKING_CHANGES.md`, in `docs/api/MQTT.md` and in the release notes, with the old and the new name and meaning.

### Must Not

- Change `slave_configuration`, the old names, or what SAT does with bit 4.
- Use the name `supports_remote_reset` for MsgID 5, bit 1, or for anything else.
- Turn another topic round because of this record.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080): no gate of its own. Host tests on the real code, red on the code before:

- `print_slavememberid()`: `supports_pump_control` and `supports_remote_water_filling` are ON with their bit at 0 and OFF with it at 1, each bit on its own.
- With the old names: ON exactly when the bit is 1.
- The other bits and `slave_configuration` give the same before and after.
- The cleanup empties the old announcement of `supports_remote_reset` in both forms, and leaves `supports_remote_water_filling` and `remote_water_filling_function` alone.

## Alternatives Considered

- **Only describe it in the documentation.** This was the first advice, because the topic then stays like that in Home Assistant. Rejected by Robert.
- **Turn both round and keep the name `supports_remote_reset`.** Not chosen: ON would read as "a reset from a distance is possible" while the bit is about filling water.
- **Turn only `supports_pump_control` round.** Robert's answer of 11:42, replaced at 11:46. The other topic would stay wrong in its name and in its direction.
- **Give the name `supports_remote_reset` to MsgID 5, bit 1, as Home Assistant does.** Not chosen: the same name would suddenly mean something else, and `supports_lockout_reset` already exists.
- **Turn the old names round too.** Not chosen: that breaks automations from 1.x that already work around it.

## Consequences

**Benefits**

- An automation or a user can trust both names.
- It happens before the first stable 2.0.0. Later it would break automations of more users.

**Trade-offs**

- Who already uses `supports_pump_control` on a 2.0.0 beta sees the opposite value after the update, without a message. In Home Assistant the entity keeps its name and its history, so the history turns round at that moment.
- `supports_pump_control` now differs from the integration `opentherm_gw` that is built into Home Assistant. That one passes bit 4 on as it is (source of Home Assistant and of its library pyotgw, read on 2026-12-26). We follow the specification.
- Who uses `supports_remote_reset` on a 2.0.0 beta loses that entity in Home Assistant and gets a new one with another name. Dashboards and automations have to be changed.

**What this does not solve**

- Bit 6 cannot tell "available" and "unknown" apart. That is in the specification.

## Related Decisions

- **ADR-106**: amended. It keeps the names of ADR-105 and said nothing about the direction of a bit. One of the 37 new names changes; the other names and the choice between old and new stay.
- **ADR-105**: superseded by ADR-106; the source of the two names.

## References

- `src/OTGW-firmware/OTGW-Core.ino`: `print_slavememberid()`, and `print_ASFflags()` for `supports_lockout_reset`.
- `src/OTGW-firmware/MQTTHaDiscovery.cpp:3957`: `kRetiredSatEntities`, the list of entities to clean up.
- `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1603-1620`.
- <https://github.com/home-assistant/core/blob/dev/homeassistant/components/opentherm_gw/binary_sensor.py>, <https://github.com/mvn23/pyotgw/blob/master/pyotgw/messages.py>.

---
id: "ADR-413"
title: "While SAT is on it also refuses the MQTT room setpoint of the OTGW32 and clears an old one when it is switched on (amends ADR-380)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-179"
  - "ADR-380"
topics:
  - "sat"
  - "external commands"
  - "room setpoint"
aliases:
  - "TASK-3781"
  - "BS=0 when SAT is switched on"
components:
  - "SAT"
  - "MQTT commands of the OTGW32"
symbols:
  - "satClearOutsideRoomSetpointStep"
  - "satOwnsControlSetpoint"
  - "otdMqttSetRoomSetpoint"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-413 While SAT is on it also refuses the MQTT room setpoint of the OTGW32 and clears an old one when it is switched on (amends ADR-380)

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
    reason: "Robert chose both parts himself, each with 'A' (direct messages 1586312517162893434 and 1586313884397080658, 2026-12-26 10:19 and 10:25). Accepted on Robert's advance approval, typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' (all ADRs you still want to put to me, I agree with in advance). The coordinator read the text on 2026-12-26; Robert did not read it"
    changed_via: adr-kit lifecycle
```

## Context

Terms: SAT (Smart Autotune Thermostat), the heating control in the firmware; PIC (programmable interface controller), the chip of the Original OTGW (OpenTherm Gateway); OT-Direct, the part of the firmware that talks OpenTherm itself, on the OTGW32; MQTT (Message Queuing Telemetry Transport); MsgID, the number of an OpenTherm message.

ADR-380 says that SAT, while it is enabled, refuses eight heating commands from outside. One of them is `BS=`, the room setpoint for the boiler (MsgID 16). Two gaps were left:

- On the OTGW32 the MQTT topic `otgw32/room_setpoint` writes the same MsgID 16 (`OTDirect.ino:3468`). It does not go through the command list, so SAT did not refuse it.
- A room setpoint from before SAT was switched on kept going to the boiler. ADR-380 names that under its negative consequences. With the refusal in place nobody could change that value until SAT was off again.

Robert decided both on 2026-12-26, by direct message, each time with "A":

- 10:19, refuse the topic too: "ook weigeren als SAT aan staat; het effect is hetzelfde als `BS=`" (refuse it too when SAT is on; the effect is the same as `BS=`). Entry 710 of the private register of SAT decisions.
- 10:25, clear the old value: "SAT wist zo'n oude waarde bij het aanzetten. Anders doet de weigering maar half werk." (SAT clears such an old value when it is switched on. Otherwise the refusal does only half the work.)

The quoted sentences are option A of the two questions; Robert's own word was "A".

Both questions were about the OTGW32. The second one said of `BS=` that it was "vermoedelijk hetzelfde" (probably the same). The answer is applied to both boards, so the `BS=0` also goes to the PIC of an Original OTGW. The coordinator reported that to Robert on 2026-12-26.

Line numbers are at origin/dev c65e147c0, in `src/OTGW-firmware/`.

## Decision

While SAT is enabled it also refuses the MQTT topic `otgw32/room_setpoint`, and when SAT is switched on it clears a room setpoint that came from outside before.

**Decision Maker:** Robert van den Breemen, 2026-12-26. The details below are by Agent: Claude (otgw-dev-2) and Agent: Claude (otgw-architect).

1. **Refusal.** The same test as for the commands: SAT enabled (`satOwnsControlSetpoint()`). A refused message is counted and named in `/api/v2/sat/status` as `BS=<value>`, and logged on telnet.
2. **Clearing.** SAT sends `BS=0` once through the normal command queue, with its own mark. That one command clears both kinds of value: on OT-Direct a `BS=` and a value of the topic (`OTDirect.ino:4979-4982`), on the PIC a `BS=` (`SetFakeSetpoint` in `gateway.asm`).
3. **When.** Each time SAT goes from off to on, and once after a restart of the gateway with SAT on, after the 60 seconds in which SAT sends nothing. If the queue is full, SAT tries again on the next pass.
4. **SAT off.** Nothing changes: the topic and `BS=` work, and nothing is cleared. A cleared value does not come back by itself; the user sends it again.

This replaces, for `BS=` only, the sentence "Values from before stay" of ADR-380. For summer mode, cooling and the operating mode that sentence stays true.

## Decision Contract

### Must

- Use the same test for the topic as for the commands of ADR-380.
- Count and name a refused message.
- Send `BS=0` through the command queue, not straight to the PIC or the OpenTherm code.

### Must Not

- Refuse or clear `otgw32/room_temp`. That is a room temperature, not a setpoint.
- Clear summer mode, cooling or the operating mode. Robert was not asked about those.
- Send `BS=0` while SAT is off.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080): no gate of its own; the host tests are the check.

- `tests/test_sat_on_clears_room_setpoint_3781.py`: once at each switch-on, once after a restart, not while SAT is off, and again after a full queue. Red on the code before.
- `tests/test_otgw32_room_text_3808.py`: the topic is refused with SAT on and accepted with SAT off.
- `tests/test_otd_tt_pic_parity.py`: what `BS=0` clears on OT-Direct.

## Alternatives Considered

- **Leave the topic free.** Rejected by Robert: the same value would be refused as `BS=` and accepted over the topic.
- **Leave the old value.** Rejected by Robert: the refusal would then keep an old value in place.
- **Put the topic in the list of `satBlocksExternalCommand()`.** That list holds commands of two letters. The topic is no command, so it gets the same test at its own place.
- **Clear only when the gateway knows of a value.** The gateway does not keep the `BS=` that a PIC holds. One extra `BS=0` is simpler and does no harm.

## Consequences

**Positive:**

- While SAT is enabled, the gateway sends no room setpoint to the boiler that came from a command or this topic, on both boards.
- The two ways to set that value behave the same.

**Negative:**

- An automation that uses the topic stops working while SAT is enabled. There is no answer over MQTT; the counter and the log show the refusal.
- After SAT is switched off, the user must send the room setpoint again.
- OpenTherm has no message to take a value back. The boiler may keep the last room setpoint itself.
- The `BS=0` after a restart is normally not needed: OT-Direct loses the value, and the gateway resets the PIC at its start (`OTGW-Core.ino:1077`), which clears it (`gateway.asm:1284`). It stays because leaving it out needs more code.

## Related Decisions

- **ADR-380**: amended. The topic joins the refusal, and its sentence about old values no longer holds for `BS=`.
- **ADR-179**: the owner rule and the test on "enabled". Unchanged.

## References

- TASK-3781.
- `src/OTGW-firmware/MQTTstuff.ino:1078-1091`, `src/OTGW-firmware/OTDirect.ino:3468-3482` and `:4967-4982`.
- PIC firmware 6.6: `other-projects/otgw-6.6/gateway.asm:1284`, `:3019-3024`, `:4258-4266`.

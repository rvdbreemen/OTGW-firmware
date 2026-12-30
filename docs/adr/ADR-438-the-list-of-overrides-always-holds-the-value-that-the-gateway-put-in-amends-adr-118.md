---
id: "ADR-438"
title: "The list of overrides always holds the value that the gateway put in (amends ADR-118)"
status: "Accepted"
date: "2026-12-30"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-118"
topics:
  - "overrides"
  - "mqtt"
  - "rest api"
aliases:
  - "TASK-3981"
  - "SW= and SH= in the overrides list"
components:
  - "Gateway override store"
symbols:
  - "recordOTOverride"
  - "OTOverrideKind"
  - "otOverrideStore"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-438 The list of overrides always holds the value that the gateway put in (amends ADR-118)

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
    reason: "Accepted by Robert on Discord, message 1587928852544360592: \"Q21: A in 2.0.3\""
    changed_via: adr-kit lifecycle
```

## Context

Terms: OTGW (OpenTherm Gateway), PIC (the microcontroller on the Original OTGW), MQTT (Message Queuing Telemetry Transport), MsgID (the number of an OpenTherm message). The gateway log names four frames: T is what the thermostat asks, R is what the gateway sends to the boiler in its place, B is the answer of the boiler, and A is what the gateway answers the thermostat in its place.

ADR-118 gave the gateway a list of active overrides. It is shown on the web page, in `GET /api/v2/otgw/overrides`, and on the MQTT topics `<label>/override` with their sensors in Home Assistant. Decision point 2 of ADR-118 says what is kept when a T was replaced: "the thermostat's original value that was replaced".

That gives the same field two meanings, and the user cannot see which one it is:

| MsgID | Command | What the list shows today |
|---|---|---|
| 1, 8, 14, 16 | CS=, C2=, MM=, TT= and TC= | the value of the gateway, since TASK-1389 |
| 56, 57 | SW=, SH= | the old value of the thermostat, when the thermostat writes this MsgID |
| 9, 27, 39 | TT=, TC=, OT= | the value of the gateway, but only when the boiler also answered (TASK-3981 closes that gap for 9 and 27) |

For 56 and 57 it is worse than ADR-118 meant. The gateway answers a replaced write with the thermostat's own old value. The list then also stores that A frame, with the label "answer", and that label promises the value of the gateway. After `SW=50`, with a thermostat that writes 60, the list says 60.

The documentation of the REST address promises the other meaning: "the values that the gateway puts in the place of a value of the thermostat or the boiler" (`docs/api/README.md`).

Two facts about the A frame decide the rule:

- **The thermostat wrote (T is a Write-Data).** The A carries the thermostat's own old value back. In recordings of testers and of the bench (389 files, read on 2026-12-30) this was so in all 161,167 full exchanges of MsgID 1 and all 9,173 of MsgID 14 that ran T, R, B, A.
- **The thermostat asked (T is a Read-Data).** The A carries the value of the gateway. In the same recordings this was so in all 12 exchanges of MsgID 27 and all 4 of MsgID 57 in which the request had been replaced.

The source of the PIC firmware 6.8 explains both: when only the data of a request was changed, the PIC puts the old data back in the answer; when the type of the message was changed too, it fills in its own value again (`SendAltResponse`, `setbyte1` and `OverrideUsed` in `gateway.asm`).

**The exception: the boiler does not know the MsgID.** For MsgID 56 and 57 the PIC then fills in a value itself: the value of `SW=` or `SH=`, or its own maximum when no command was given (`hotwaterreturn` and `maxchsetptret`). A 1.x recording shows both. With a replaced write of MsgID 57 the A carried the 31.0 of the gateway and not the 36.0 of the thermostat (14 times: `T90392400 R10391F00 BF0390000 AD0391F00`). Without a replaced request a write of 48.0 to MsgID 56 came back as 55.0 (13 times: `T10383000 B70380000 A50383700`). So an A of MsgID 56 or 57 does not prove on its own that a command is active.

Code references are at origin/dev 74fba93c2: `print_f88()` and `recordOTOverride()` in `src/OTGW-firmware/OTGW-Core.ino`, `OTOverrideKind` in `OTGW-Core.h`.

## Decision

The list of overrides holds, for every MsgID, the value that the gateway put in, and never the value that it replaced.

**Decision Maker:** User: Robert van den Breemen, 2026-12-30: "Q21: A in 2.0.3" (Discord message 1587928852544360592, 21:22 local time, 20:22:20 UTC). The change ships in 2.0.3, not in 2.0.2. The proposal was by Agent: Claude (otgw-architect), after a finding of Claude-dev in TASK-3981.

1. **A replaced request.** When an R with a Write-Data replaced a T of the same MsgID, and differs from it, the list stores the value of the R, with the label `substituted`. The value of the T is not stored. For MsgID 27 this does not count when the PIC measures the outside temperature with its own sensor: it sends that measurement to the boiler in the same way.
2. **An answer of the gateway.** An A is stored, with the label `answer`, only when it is a Read-Ack. A Write-Ack is never stored: it can carry the old value of the thermostat, the value of the gateway, the PIC's own maximum or no value, and the frame does not show which one. For MsgID 56 and 57 a Read-Ack counts only when the gateway had also replaced the request.
3. **An R without a T of the same MsgID** counts as today, for MsgID 1, 8, 14 and 16 only. The OTGW32 also shows its own requests as R, so a wider rule would call ordinary requests an override.
4. **The names stay.** The fields of the REST address, the two labels, the topics and the sensors keep their names. Only the value changes, and for MsgID 56 and 57 the label becomes `substituted` in the case above.

The main values on MQTT, in Home Assistant and in SAT (Smart Autotune Thermostat) do not change. Robert decided that on 2026-12-30 (Q19 = A, Discord message 1587924886955757620).

Which other A frames are an override at all is part of TASK-3981 and fits in ADR-118. That includes the exact test for an own outside sensor.

## Decision Contract

### Must

- Store the value of the R for a replaced write of MsgID 56 and 57.
- Keep the values that MsgID 1, 8, 14 and 16 show today.
- Say in the release notes that the override sensors of `SW=` and `SH=` can show another number after the update, and why.
- Update the comment at `OTOverrideKind`, `docs/api/README.md` and `docs/api/MQTT.md` in the same change.

### Must Not

- Store the value of a T, or of an A that is a Write-Ack.
- Change what `is_value_valid_for_master_topic()` lets through.
- Put the change for MsgID 56 and 57 in 2.0.2.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080). The gate is a host test on the real code, with these cases:

- MsgID 56 and 57, T Write-Data 60, R 50, B 50, A 60: the list says 50 and `substituted`. On the old code it says 60.
- MsgID 27 and 57, T Read-Data, R, B, A Read-Ack: the list says the value of the gateway, and at no moment the 0 of the question.
- MsgID 1 and 14: the same result as on the old code.
- A Write-Ack without an R before it: nothing is stored.
- MsgID 57, T Write-Data 36, R 31, B Unknown-DataID, A Write-Ack 31: the list says 31 and `substituted`.
- MsgID 57, T Read-Data, no R, with or without a B Unknown-DataID, A Read-Ack: nothing is stored.
- MsgID 27, R with the measurement of an own outside sensor: nothing is stored.

**Not proven yet:** no recording that was read holds a replaced write of MsgID 56, or one of MsgID 57 that the boiler accepted. For those the behaviour of the PIC was read in its source, and the same path was seen in the recordings of MsgID 1 and 14. A thermostat that writes MsgID 56, with `SW=` active, would show it. Nothing was run on a device.

## Alternatives Considered

- **Keep ADR-118 as it is.** Nothing to build, but `SW=50` keeps showing as 60, next to a mark that says "override".
- **Store the old value everywhere, also for CS= and MM=.** That is consistent too, but it takes back TASK-1389 and shows the user a number that they did not set.
- **Show both values, with a second field.** The most complete. It costs 4 bytes for each of the 11 places in the list, a new field and a new topic, while the old value can already be followed in the log and, with separate sources switched on, on the topic of the thermostat. It can still be added later.
- **Only correct the documentation.** Then the difference between the MsgIDs stays, and every program has to know it.

## Consequences

**Benefits**

- One field, one meaning. The page can show the number next to "Override" without an exception per MsgID.
- The label `answer` is true again in every case.
- A replaced question no longer stores a 0 for the short time until the answer comes.

**Trade-offs**

- The override sensors of MsgID 56 and 57 in Home Assistant show another number after the update, for who uses `SW=` or `SH=` with a thermostat that writes these values itself. An automation that uses the old number notices that.
- The list no longer shows which value was replaced.
- `SH=` or `SW=` can be active and still drop out of the list, 10 minutes after the last replaced request. This happens when the thermostat only reads the MsgID and the boiler does not know it: the PIC replaces that question once, and after that it answers without an R. The list cannot tell that answer from the PIC's own maximum, and showing no override is better than showing one that nobody set.

**Risks and mitigations**

- *Risk:* a PIC firmware older than 6.8 answers in another way. *Mitigation:* the R frame is what goes to the boiler, whatever the answer is, and the rule for a write uses only the R.
- *Risk:* the 1.x line keeps the old meaning. There ADR-082 of that branch rules, and the old value is also shown for CS= and MM=. *Mitigation:* that line needs its own decision with its own task (TASK-3983); this record changes nothing there.

## Open Questions

None.

## Related Decisions

- **ADR-118**: amended, Decision point 2: for a replaced T the list keeps the value of the R, not that of the T. The other points stay.
- **ADR-096**, **ADR-103**: which value is the main value. Unchanged.
- **ADR-097**: a Write-Ack often carries no value with a meaning. Unchanged; point 2 follows it.

## References

- TASK-3981 (the mark in the log and the list), TASK-3976 (the web page), TASK-1389 (MsgID 14 shows the value of the gateway).
- `gateway.asm` of PIC firmware 6.8 (not in this repository): `MessageID56`, `MessageID57`, `SendAltResponse`, `setbyte1`, `UpdateRequest`.
- Recordings: 389 files `otframes.log` or `telnet.log` in the private field data, counted per exchange on 2026-12-30. The exchanges with Unknown-DataID come from `oldlogs/otgw(1).log` in the same data.

---
id: "ADR-384"
title: "The repeat time of the SAT values on MQTT is kept in 16 bits (amends ADR-111)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-111"
  - "ADR-174"
topics:
  - "mqtt publishing"
  - "static ram"
  - "sat"
aliases:
  - "16-bit repeat time"
  - "nextRepublishS"
components:
  - "MQTT"
  - "SAT"
symbols:
  - "SATShadowF"
  - "SATShadowI"
  - "SATShadowB"
  - "SATShadowS"
  - "satHeartbeatDue"
  - "satNextDeadline"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-384 The repeat time of the SAT values on MQTT is kept in 16 bits (amends ADR-111)

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Robert approved the task (interactive, answered 23:37), not this text"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive 2026-12-24 (2026-12-23 23:15 UTC) in the otgw-architect session: 'Accepteren (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

Terms used below: SAT (Smart Autotune Thermostat), the heating control in the firmware; MQTT (Message Queuing Telemetry Transport); RAM (random access memory); B (byte).

SAT publishes a value on MQTT when it changes, and repeats an unchanged value after a random time between 7 and 11 minutes (ADR-111). For that, every value has a small record in static RAM: the last value, the time of the next repeat, whether it was ever published, and a counter for "send everything again" (`SATmqttPublish.h:167-195`).

The time takes 32 bits, in milliseconds. It never lies more than 11 minutes ahead, so 16 bits in whole seconds are enough. Together with the padding that disappears, each record becomes 4 B smaller:

| Record | Number | Size now | Size after | Saved |
|---|---|---|---|---|
| `SATShadowF` | 106 | 12 B | 8 B | 424 B |
| `SATShadowI` | 42 | 12 B | 8 B | 168 B |
| `SATShadowB` | 57 | 8 B | 4 B | 228 B |
| `SATShadowS` | 20 | 32 B | 28 B | 80 B |
| Together | 225 | 2872 B | 1972 B | 900 B |

The number and the present size were read from the symbols of beta.777. The size after is calculated; nothing has been built.

ADR-111 writes down the 32-bit field and the comparison with `millis()` in its sub-rules 1, 2 and 3, and calls those sub-rules binding. So the change needs this ADR.

Robert decided on 2026-12-23, interactive, answered 23:37, on the question whether 900 B may be freed this way: "Ja, na RC2 (Recommended)".

Line numbers are at origin/dev 42fbf684a, in `src/OTGW-firmware/`.

## Decision

The four SAT publish records keep the time of the next repeat as the low 16 bits of the uptime in whole seconds.

1. **Field.** `uint32_t nextRepublishMs` becomes `uint16_t nextRepublishS`, placed so that no padding is left. The sizes are 8, 8, 4 and 28 B.
2. **Clock.** `platformUptimeSeconds()` (`platform_esp32.h:1080`), which comes from a 64-bit timer. Its low 16 bits wrap every 65536 s, which is 18.2 hours.
3. **When a repeat is due.** `left = (uint16_t)(nextRepublishS - now)`. The repeat is due when `left` is 0 or more than 661. A repeat is never planned more than 660 s ahead, plus 1 s for point 4, so a larger number means that the time has passed.
4. **0 is never a planned time.** `SATShadowB` uses 0 for "never published". A computed 0 becomes 1.
5. **JSON messages stay as they are.** The five timers of `publishJsonAttrIfChanged()` stay 32 bits in milliseconds, with their own two helpers. Making them smaller saves at most 10 B and is not worth a change.
6. **The rest of ADR-111 stays.** The repeat stays random between 7 and 11 minutes and the first one between 0 and 11 minutes, now rounded to a second. A changed value goes out at once. The record is written before the message is sent.

This replaces in ADR-111: the field in sub-rule 1, the due check and its reason in sub-rule 2, the unit of the planned time in sub-rules 2 and 3, and the risk about the 49.7 day wrap of `millis()`. It also records the counter `epoch` in the four records. The code has had it since TASK-1603; the text of ADR-111 does not show it.

## Decision Contract

### Must

- Use the check of point 3 in all four typed helpers, through one shared function.
- Guard the four sizes with a `static_assert` each.
- Keep the limit 661 derived from the longest repeat time, not as a number of its own.

### Must Not

- Compare the 16-bit times with a signed difference.
- Change a topic, a payload, a setting or how SAT controls the boiler.

### Exceptions

- None.

### Verification

- Host tests with the real helpers: a repeat after 7 to 11 minutes, also across the wrap of 18.2 hours; a record that nobody looked at for 10, 18.3, 20 and 40 hours repeats within 11 minutes (18.3 hours is the worst case, just after the wrap); a computed 0 does not count as "never published". The second test is red with a signed difference.
- `scripts/check_static_ram.py` before and after on the same commit base.
- On a unit: one hour of MQTT with the repeat times of a few unchanged topics.

## Alternatives Considered

- **A. Leave it.** Rejected: 900 B of static RAM for a precision and a range that nothing uses.
- **B. 16 bits with a signed difference**, the usual form of such a check. Rejected: it is right only when the record is looked at again within 9.1 hours. While SAT is off or MQTT is down nobody looks (`SATcontrol.ino:5743-5744`). After 10 hours it can say "not due" for up to 9.1 hours more.
- **C. One repeat time for a group of values.** Rejected: the values of a group then go out together, and the random times of ADR-111 exist to prevent that.

## Consequences

**Benefits**

- About 900 B less static RAM on every board.
- The wrap of `millis()` after 49.7 days no longer matters for these records.

**Trade-offs**

- The check is less familiar than the usual one and needs its comment and tests.
- A longest repeat time above 18 hours would need a wider field. At 11 minutes that is far away.

**Risks and mitigations**

- *Risk*: a record that nobody looked at for about 18.3 hours, or a wrap of 18.2 hours longer, can look as if its time still has to come. *Mitigation*: that lasts at most 11 minutes, the normal repeat time. A changed value goes out at once.
- *Risk*: the saving is smaller after a build. *Mitigation*: the four `static_assert` lines fix the sizes, and the RAM check shows the total.

## Related Decisions

- ADR-111: amended as described above. Its other sub-rules stay.
- ADR-174: resending when Home Assistant comes back. The counter for it stays 8 bits.

## Enforcement

Guideline-level (ADR-080): no pattern in the source shows a wrong comparison. The `static_assert` lines and the host tests of TASK-3792 guard it.

## References

- TASK-3792 (this change), TASK-722 (the change behind ADR-111), TASK-1603 (the counter), TASK-3705 (same functions, never at the same time), TASK-3765 (other MQTT buffers).
- `SATmqttPublish.h:167-195`, `SATmqttPublish.cpp:183-191`, `SATcontrol.ino:5743-5744`, `platform_esp32.h:1080-1082`.

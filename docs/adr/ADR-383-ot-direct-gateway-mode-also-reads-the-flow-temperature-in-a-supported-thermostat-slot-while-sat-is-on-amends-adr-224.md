---
id: "ADR-383"
title: "OT-Direct gateway mode also reads the flow temperature in a supported thermostat slot while SAT is on (amends ADR-224)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-224"
  - "ADR-333"
  - "ADR-422"
  - "ADR-440"
topics:
  - "ot-direct"
  - "flow temperature"
  - "sat"
aliases:
  - "MsgID 25 slot"
components:
  - "OT-Direct"
  - "SAT"
symbols:
  - "otdRetSlotTaken"
  - "otdRetWanted"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-383 OT-Direct gateway mode also reads the flow temperature in a supported thermostat slot while SAT is on (amends ADR-224)

## Status

Accepted, 2026-12-23.

Amended by ADR-422 (Accepted 2026-12-26): no own read of MsgID 25 while the thermostat asked it in the last 45 s, a new try after 10 s while SAT still has a fresh value, and both reads stop after three Unknown-DataID answers in a row instead of at the stored mark.

Amended by ADR-440 (Accepted 2027-01-02): the slot of a supported thermostat question may also carry an own read of an identity MsgID, also while SAT is off; the maximum of two replaced questions per 30 s is shared, and the reads of 25 and 28 go first.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal, on Robert's decision of 2026-12-23 at 19:37"
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 20:26 on 2026-12-23: 'Ja, accepteren (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

Terms used below: SAT (Smart Autotune Thermostat), the heating control in the firmware; PIC (programmable interface controller), the chip of the classic gateway; OT-Direct, the interface of the OTGW32 that talks OpenTherm itself; MsgID 25, the flow temperature of the boiler; MsgID 28, the return temperature; MQTT (Message Queuing Telemetry Transport); RAM (random access memory).

SAT needs the flow temperature. Without a valid one for 60 s it hands the boiler back to the thermostat and does not regulate (ADR-333, `SATcontrol.ino:4865-4881`). When no value has come since boot, it waits 360 s first.

In gateway mode the thermostat decides what is asked. Some thermostats never ask MsgID 25. The gateway can then ask it only in the slot of a request that the boiler does not support (`otdAltSlotTaken()`, `OTDirect.ino:2973`). A thermostat that asks only supported values gives no such slot, so SAT never regulates there.

For MsgID 28 the same problem was solved in ADR-224: once per 30 s the gateway takes the slot of one supported read, sends its own read to the boiler, and answers the thermostat with the boiler's last value, which is less than 30 s old. That is built (`OTDirect.ino:3023-3121`).

Robert decided on 2026-12-23, interactive 19:37, on the question whether 2.0.0 may solve this on the OTGW32 only: "Alleen OTGW32 (Recommended)". The question said that a PIC can ask MsgID 25 only when the thermostat leaves a slot free, and that a way around it with `UI=` writes to the memory of the PIC and costs the thermostat a value.

Line numbers are at origin/dev deb2301e3, in `src/OTGW-firmware/`.

## Decision

On OT-Direct in gateway mode the slot of ADR-224 also carries a read of MsgID 25, while SAT is on and no valid MsgID 25 has come for 30 s.

1. **Same slot, same rules.** The choice of the thermostat read that may be replaced, the answer from the cache and its age limit of 30 s stay as in ADR-224.
2. **MsgID 25 goes first.** When both 25 and 28 are due, 25 gets the slot: without it SAT does not regulate at all, without 28 it has a fallback.
3. **Each value has its own 30 s.** With one shared 30 s they would take turns, 25 would come once per 60 s, and SAT would hand the boiler back again and again. At most two thermostat reads per 30 s get a cached answer, and today that is one.
4. **Also while SAT has handed the boiler back.** For MsgID 25 the condition is "SAT enabled, no simulation", not "SAT is regulating at this moment". Otherwise SAT could not come back. Reading a temperature controls nothing. For MsgID 28 the condition stays as it is.
5. **It stops** when the boiler has answered MsgID 25 with Unknown-DataID three times (`isBoilerMsgIdUnsupportedRead(25)`), as for 28.
6. **A PIC board does not change.** SAT asks with `PM=25`, which works only when the thermostat leaves a slot free. If it does not, the boiler stays with the thermostat, and the web page says why: this thermostat never asks for the flow temperature and leaves the gateway no room to ask, so SAT cannot regulate here.

## Decision Contract

### Must

- Keep exactly one frame to the boiler per thermostat frame.
- Use one slot function for both values, with the value to read as its parameter.
- Let a slot of an unsupported request go first, as today.
- Show the text of point 6 on the web page (new; the API already has `flow_temp_missing` and `pm25_no_slot`, no web page text uses them), on a PIC board only when SAT has handed back for a missing flow temperature and no slot was found.

### Must Not

- Replace MsgID 0, 9 or 100, a write, a value with an `SR=` or `UI=` rule, or the value that is being read.
- Answer the thermostat with a value of 30 s or older.
- Read MsgID 25 this way when SAT is off.
- Send `UI=` from the firmware to make room.

### Exceptions

- **No repeated read.** A thermostat that asks nothing that may be replaced, or asks it less than once per 30 s, gives no slot. SAT then hands the boiler back, as on a PIC, and the page says so with the same text.
- **Master and monitor mode** are not affected.

### Verification

Guideline-level (ADR-080): no gate of its own; host tests on the real code are the check. None has run yet.

- `tests/test_otd_gateway_alt_slots.py`, extended, with a thermostat that asks only supported values and never 25. SAT on: MsgID 25 reaches the boiler every 30 to 35 s, and the number of boiler frames equals the number of thermostat frames. Red on the present code.
- 25 and 28 both missing: both are read, 25 first, and neither gets older than 60 s with a read that repeats every 3 s.
- The replaced read repeats every 15 s: MsgID 25 never gets older than 60 s.
- After a hand-back for a missing flow: the read goes on, a value comes, SAT resumes. Red on the present code.
- SAT off, simulation, three times Unknown-DataID, a thermostat that asks 25 itself: no read of our own.
- The replay with the recorded thermostat of ADR-224 gives the same frames as before.
- Bench, OTGW32: only with a thermostat and boiler simulator. Otherwise field proof on a unit whose thermostat never asks MsgID 25.

## Alternatives Considered

- **A. Frames of our own between those of the thermostat.** Rejected in ADR-224: more load on the boiler, and it can delay the thermostat.
- **B. One shared 30 s for both values.** Rejected: see point 3.
- **C. Regulate without a flow temperature.** Rejected in ADR-333: SAT needs it to control the burner.
- **D. The same on a PIC with `UI=`.** Rejected by Robert's choice: it writes to the memory of the PIC, and the thermostat loses that value.
- **E. Do nothing.** Rejected by Robert: SAT then never works with such a thermostat.

## Consequences

**Positive:**

- SAT works on an OTGW32 with a thermostat that never asks the flow temperature, when it repeats another read.
- The flow temperature also reaches MQTT and Home Assistant there.

**Negative:**

- Up to two thermostat reads per 30 s are answered with a value of less than 30 s old. A thermostat that compares its readings could notice. That is not known for any model.
- The two boards differ: the same thermostat can work with SAT on an OTGW32 and not on a classic gateway. The manual must say so.
- About 4 bytes of RAM for the second time stamp (estimate).

## Open Questions

- [x] Robert: accept the whole text. - **Answered 2026-12-23 by User: Robert van den Breemen:** Accepted by Robert, interactive 20:26 on 2026-12-23 in the coordinator session: 'Ja, accepteren (Recommended)'. The question named SAT on, 30 s without a value, one repeated read of the thermostat, an answer of less than 30 s old, at most twice per 30 s, a thermostat that repeats nothing, the text on a PIC, and that nothing has been tested.

## Related Decisions

- ADR-224: amended. "At most one thermostat frame per interval" becomes one per interval for each of the two values, and MsgID 25 also goes on during a hand-back.
- ADR-333: unchanged. The hand-back without a flow temperature stays.
- ADR-223: the same scoped deviation as in ADR-224.

## References

- TASK-3779 (the work), TASK-1759 (the slot for MsgID 28), TASK-1653 (`PM=25` on a PIC).
- Register entries 276, 287, 290, 291, 620 and 621 (private register).
- `src/OTGW-firmware/OTDirect.ino:3023-3121`, `:3442-3450`; `SATcontrol.ino:2121-2166`, `:3317-3327`, `:4855-4900`.

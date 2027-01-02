---
id: "ADR-422"
title: "The gateway's own read of the flow temperature waits 45 s for the thermostat, tries again after 10 s and stops after three Unknown-DataID answers (amends ADR-383 and ADR-224)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-224"
  - "ADR-333"
  - "ADR-383"
  - "ADR-440"
topics:
  - "sat"
  - "ot-direct"
  - "flow temperature"
aliases:
  - "TASK-3779"
  - "MsgID 25 read in the place of a thermostat read"
components:
  - "OT-Direct"
  - "SAT"
symbols:
  - "otdRetWanted"
  - "otdRetEligibleId"
  - "isBoilerMsgIdUnsupportedRead"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-422 The gateway's own read of the flow temperature waits 45 s for the thermostat, tries again after 10 s and stops after three Unknown-DataID answers (amends ADR-383 and ADR-224)

## Status

Accepted, 2026-12-26.

Amended by ADR-440 (Accepted 2027-01-02): the slot of a supported thermostat question may also carry an own read of an identity MsgID, also while SAT is off; the maximum of two replaced questions per 30 s is shared, and the reads of 25 and 28 go first.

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
    reason: "Robert accepted it, on 2026-12-26 at 21:36 (2026-12-26T20:36:52Z): '1 ja 2 ja' (1 yes, 2 yes), to the coordinator, who put point 5 (stop after three Unknown-DataID answers) to Robert separately. Robert chose the text of criterion 3 of TASK-3779 at 21:28. Robert has not read the text of this ADR"
    changed_via: adr-kit lifecycle
  - date: 2026-12-27
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "MsgID 70 and 101 added to point 7, status unchanged. Robert, interactive in the coordinator session on 2026-12-27: 'Ja, meenemen (Recommended)', passed on by the coordinator in a message of 09:21. The question said that ADR-422 gets these two numbers. otgw-architect had advised it at 00:11"
    changed_via: "edit by otgw-dev on the coordinator's order, because otgw-architect was offline"
```

## Context

Terms: SAT (Smart Autotune Thermostat), the heating control in the firmware; OT-Direct, the part of the firmware that talks OpenTherm itself, on the OTGW32; PIC (programmable interface controller), the chip of the Original OTGW (OpenTherm Gateway); MsgID, the number of an OpenTherm message; MsgID 25, the flow temperature; MsgID 28, the return temperature.

ADR-383 lets the OTGW32 read MsgID 25 itself in the place of a read of the thermostat, and answers that read with the boiler's last value. Building it (TASK-3779) and a review on 2026-12-26 showed four problems. All four were found by reading the code; nothing of the new rule has run.

1. **The text contradicts itself.** The Decision lets the gateway read after 30 s without a value. The Verification says that a thermostat that asks MsgID 25 itself loses no read. But a thermostat that does ask it can skip a turn. otgw-dev measured the local recordings of nine gateways (329 hours, 151,521 questions): one of them had 20 pauses between 30 and 33 s in 25 hours, and another had three pauses of 48.8 to 51.8 s in 48 hours.
2. **One lost answer is enough for a hand-back.** The gateway reads at 30 s and at 60 s. At 60 s the value is too old and SAT gives the boiler back (ADR-333).
3. **Point 5 names the wrong function.** It says "three times" Unknown-DataID, but `isBoilerMsgIdUnsupportedRead()` is true after the first one (`OTGW-Core.ino:6451-6454`). That mark is stored, and only a real answer clears it (`:6426`). When the thermostat never asks MsgID 25, the gateway's own read is the only one that can bring that answer. So one wrong answer would stop SAT there for good, also after a restart. MsgID 28 has the same today.
4. **Nine questions carry an index.** For MsgID 11, 13, 89, 91, 93, 94, 95, 106 and 108 the question says which entry or which character it wants (OpenTherm specification v4.2). The cache keeps one value per MsgID, so the thermostat can get the value of another entry. This is in the code for MsgID 28 today.

Line numbers are at 87a88d30f, in `src/OTGW-firmware/`.

## Decision

The gateway reads MsgID 25 itself only when the thermostat has not asked it for 45 s, tries again after 10 s while SAT still has a usable value, and stops only after three Unknown-DataID answers in a row.

1. **The thermostat goes first.** No read of our own while the last read of MsgID 25 by the thermostat is less than 45 s old. The code has that time already (`state.otBus.pm25.t25ReadMs`, `SATpm25Poll.h:47`). When the thermostat never asked it, the 45 s count from the start of the gateway.
2. **When.** The other conditions of ADR-383 stay: SAT enabled, no simulation, and no valid MsgID 25 for 30 s.
3. **Trying again.** Between two reads of our own are 10 s while the flow temperature still counts as fresh for SAT (ADR-333), else 30 s. With no answer the reads go out at 30, 40 and 50 s. SAT gives the boiler back at 60 s, and the next read is at 80 s. The times are the earliest: a read waits for a question of the thermostat that may be replaced. MsgID 28 keeps its 30 s.
4. **How often.** At most two reads of the thermostat per 30 s get the boiler's last value. While the boiler does not answer our reads that can be four: three for MsgID 25 and one for MsgID 28.
5. **Stopping.** Our own reads of MsgID 25 or 28 stop after three Unknown-DataID answers in a row to that MsgID. Any other answer, or a restart, starts the count again. MsgID 28 uses the counter that exists (`getUnknownCount()`). That counter leaves MsgID 25 out (`otdPicMandatoryId()`, `OTDirect.ino:2668`), so 25 gets a count of its own.
6. **The stored mark does not change.** SAT, the reads on a PIC board and the web page keep using it. SAT still gives the boiler back at the first Unknown-DataID; point 5 only lets it come back.
7. **Questions with an index** (MsgID 11, 13, 89, 91, 93, 94, 95, 106 and 108) are never replaced, for both values. Neither are MsgID 70 and 101: as in MsgID 0, the thermostat sends flags of its own in the question, and a changed flag must reach the boiler at once.

## Decision Contract

### Must

- Keep exactly one frame to the boiler per frame of the thermostat.
- Use one function for both values, as ADR-383 says.
- Show with a test that frames of OT-Direct set `t25ReadMs`.

### Must Not

- Replace a read for MsgID 25 while the thermostat asked MsgID 25 in the last 45 s.
- Answer the thermostat with a value of 30 s or older.
- Go on every 10 s when SAT has no usable value any more.
- Change the stored mark or `otdPicMandatoryId()`.

### Exceptions

- **A thermostat that asks MsgID 25 less than once per 45 s** counts as one that does not ask it: reads of our own go out in between.
- **A thermostat that stops asking MsgID 25.** The first read of our own comes after 45 s at the earliest. When the question that may be replaced comes only every 15 s or less often, SAT can give the boiler back once.

### Verification

Guideline-level (ADR-080): no gate of its own; host tests on the real code are the check. None has run yet. In `tests/test_otd_gateway_alt_slots.py`:

- A thermostat that asks MsgID 25 every 41 s: no read is replaced for MsgID 25. Also not in the first 45 s after a restart.
- One that never asks it, with one or two lost answers and a question every 3 s: SAT keeps a fresh value. Red with a fixed 30 s.
- A boiler that never answers: reads at 30, 40 and 50 s, then every 30 s. Never more than four replaced reads in 30 s.
- One or two Unknown-DataID answers and then a value: the reads go on and SAT comes back. Three in a row: they stop. A restart with the stored mark set: they go on. Red with the function that ADR-383 names.
- A thermostat that reads MsgID 11 or 93 with a changing index: it never gets a cached answer. Red on the present code.

## Alternatives Considered

- **Leave ADR-383 as it is.** One lost answer or one wrong Unknown-DataID then ends the control by SAT.
- **Wait 30 s for the thermostat instead of 45 s.** One of the nine gateways had 20 pauses between 30 and 33 s in 25 hours, so its thermostat would lose reads for nothing.
- **Try again every 10 s without an end.** A boiler that never answers would then cost the thermostat a read every 10 s for good.
- **Change the stored mark to three answers.** SAT, the PIC reads, MQTT (Message Queuing Telemetry Transport) and the web page use it too. That is a larger change than this problem needs.
- **A cache per index.** More memory, for questions that a thermostat seldom asks (estimate).

## Consequences

**Positive:**

- One or two lost answers no longer end the control by SAT, when the thermostat repeats its question often enough.
- One wrong Unknown-DataID no longer stops the reads for good.
- The thermostat no longer gets the value of another index.

**Negative:**

- With lost answers the thermostat gets up to four values from memory in 30 s instead of two.
- After every restart a boiler that does not know MsgID 25 or 28 is asked up to three more times.
- Pauses longer than 45 s do occur: three in the 329 hours that were measured, all at one gateway. Such a thermostat loses a read now and then. A longer wait would leave less than 15 s before SAT gives the boiler back.
- None of the recordings has a thermostat that talks but never asks MsgID 25, so that case rests on host tests only.
- One byte of memory for the count of MsgID 25 (estimate).

## Open Questions

- [x] Robert: accept this text? DECIDED: yes, on 2026-12-26 at 21:36 (2026-12-26T20:36:52Z): '1 ja 2 ja' (1 yes, 2 yes). Before that Robert chose the text of criterion 3 of TASK-3779, interactive at 21:28: "Nieuwe tekst (Recommended)". Point 5 was put to Robert separately and is in the yes. The three MsgIDs 93, 94 and 95 and the measured pauses were corrected in the text around the same time and were not put to Robert.

## Related Decisions

- **ADR-383**: amended. Its point 2 stays; the 30 s of point 3 becomes points 1, 3 and 4 here; its point 5 becomes points 5 and 6 here.
- **ADR-224**: amended. Reads of MsgID 28 stop after three Unknown-DataID answers instead of at the stored mark, and questions with an index are never replaced.
- **ADR-333**: unchanged. The 60 s and the hand-back stay.

## References

- TASK-3779; register entry 291 for the 30 s of MsgID 28 (private register).
- `OTDirect.ino:3225-3290`, `OTGW-Core.ino:6405-6460`, `SATpm25Poll.h:47`.
- `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1737-1766`, `:2124`, `:2190`, `:2432`, `:2441`, `:2485`, `:2494`.

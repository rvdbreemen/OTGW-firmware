---
id: "ADR-410"
title: "The own status frame of OT-Direct follows the same rule for its bits as the relayed one (amends ADR-229)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-229"
  - "ADR-378"
topics:
  - "otdirect"
  - "opentherm"
  - "master-status"
  - "pic-parity"
aliases:
  - "TASK-3877"
  - "own MsgID 0 frame"
  - "CL= and C2= without a thermostat"
components:
  - "The status frame that OT-Direct sends by itself"
symbols:
  - "buildStatusRequest"
  - "otdRelayedStatusHB"
  - "otdStatusCmdNow"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-410 The own status frame of OT-Direct follows the same rule for its bits as the relayed one (amends ADR-229)

## Status

Accepted, 2026-12-26.

## Status History

```yaml
status_history:
  - date: 2026-12-26
    status: Proposed
    changed_by: "Agent: Claude (otgw-dev-2)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-26
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "For the repair itself: Robert, interactive in the coordinator session, 2026-12-25 23:48 (2026-12-25T22:48:58Z): 'Hele voorstel'. For this text: Robert van den Breemen, typed 2026-12-24 02:37 in the coordinator session (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They gave this in advance and did not read this text. otgw-architect read it and agreed, 2026-12-26 08:30; the coordinator allowed this acceptance, 2026-12-26 08:25"
    changed_via: adr-kit lifecycle
```

## Context

OT-Direct is the part of the firmware that talks OpenTherm by itself, on a board without the PIC (the separate processor of the Original OTGW). The status message, MsgID 0, tells the boiler among other things whether cooling (bit 2) and the second heating circuit, CH2 (bit 4), are on.

The gateway sends such a message in two ways:

- It passes on the message of the thermostat, and changes some bits first. ADR-229 gives the rule for that.
- It makes its own message in master mode, and in gateway mode while no thermostat is connected. ADR-229 says nothing about that message.

In its own message the two bits stayed off after `CL=50` (cooling level) or `C2=40` (setpoint of CH2), unless `CE=1` or `H2=1` was sent too. The boiler then got the value but not the permission to use it. The PIC has one rule for both messages (`readstatus`, `other-projects/otgw-6.6/gateway.asm:2712-2742`). The audit of 2026-12-25 found the difference (TASK-3877).

## Decision

The status message that OT-Direct makes by itself gets its bits from the same function and the same command state as the message of the thermostat that it passes on.

**Decision Maker:** Robert van den Breemen chose the repair, interactive in the coordinator session, 2026-12-25 23:48 (2026-12-25T22:48:58Z): "Hele voorstel" (the whole proposal), on the question which findings of the OpenTherm audit are repaired before the third release candidate. The form below is by Agent: Claude (otgw-dev-2 and otgw-architect).

1. **Starting point.** The passed-on message starts with the bits of the thermostat. The own message starts with the bits that the commands and the board have set (`otMasterStatusFlags`).
2. **Cooling.** While a `CL=` value is in force, bit 2 is on, until `CE=0`.
3. **CH2.** While a `C2=` value is in force, bit 4 is on, until `H2=0`.
4. **What stays.** `CE=1` or `H2=1` alone still sets its bit in the own message. In the message of the thermostat it still changes nothing (ADR-229). The extra rule for bit 0 (heating) of the own message stays: without a control setpoint in force and without SAT, that bit is off.

ADR-229 itself does not change: it still holds for the message of the thermostat.

## Decision Contract

### Must

- `buildStatusRequest()` takes its bits from `otdRelayedStatusHB()`, with `otMasterStatusFlags` as the start and `otdStatusCmdNow()` as the command state.
- Without a command in force, the own message is the same as before this decision.

### Must Not

- Compute bits 1, 2, 4, 5 or 6 of the own message in a second place.

### Exceptions

- None.

### Verification

- `tests/test_otd_cool_ch2_defaults.py`, class `OwnFrame`: runs the real frame builder, in master mode and in gateway mode without a thermostat. It fails on the code before this decision.

## Alternatives Considered

- **Let `CL=` and `C2=` set the bits in `otMasterStatusFlags`.** Then a second place knows the rule, and every way in which a value ends (a new command, a mode change, a time limit) must clear the bit too.
- **Leave it, and tell users to send `CE=1` or `H2=1` as well.** The gateway then differs from the PIC, and it accepts a command that has no effect.

## Consequences

**Positive:**

- `CL=` and `C2=` work without a thermostat, as they do with one and as on the PIC.
- One function holds the rule for both messages.

**Negative:**

- A user without a thermostat who has sent `CL=` or `C2=` and got no effect until now, gets cooling or CH2 after the update. `CE=0` or `H2=0` switches it off again, and the release notes say so.
- A `CL=` or `C2=` value from before SAT (the thermostat function of the firmware) was switched on stays in force, so its bit goes out too. Whether SAT must end such a value is a question about SAT and is not decided here.
- Not tested with a cooling unit or a second heating circuit, only in tests on a computer.

## Related Decisions

- **ADR-229**: the rule for the message of the thermostat. This decision uses the same rule for the own message.
- **ADR-378**: when OT-Direct sends its own messages. Unchanged by this decision.

## References

- TASK-3877.
- `src/OTGW-firmware/OTDirect.ino` (`buildStatusRequest`, `otdRelayedStatusHB`, `otdStatusCmdNow`).
- `other-projects/otgw-6.6/gateway.asm:2712-2742` (`readstatus`).

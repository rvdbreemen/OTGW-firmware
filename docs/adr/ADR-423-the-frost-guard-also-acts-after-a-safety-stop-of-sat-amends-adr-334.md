---
id: "ADR-423"
title: "The frost guard also acts after a safety stop of SAT (amends ADR-334)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-334"
  - "ADR-344"
  - "ADR-379"
  - "ADR-381"
topics:
  - "sat"
  - "frost guard"
  - "safety stop"
aliases:
  - "TASK-3780"
  - "frost protection after a safety stop"
components:
  - "SAT"
symbols:
  - "satFrostGuardService"
  - "satFrostOwnerInput"
  - "bSafetyTripped"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-423 The frost guard also acts after a safety stop of SAT (amends ADR-334)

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
    reason: "Robert accepted it, on 2026-12-26 at 21:36 (2026-12-26T20:36:52Z): '1 ja 2 ja' (1 yes, 2 yes), to the coordinator, who put point 3 (the guard also acts when the boiler reports a fault) to Robert separately. Robert chose the repair at 21:27. Robert has not read the text of this ADR"
    changed_via: adr-kit lifecycle
```

## Context

Terms: SAT (Smart Autotune Thermostat), the heating control in the firmware; PIC (programmable interface controller), the chip of the Original OTGW (OpenTherm Gateway); CS= and CH=, the commands for the flow setpoint and for central heating on or off.

The frost guard asks the boiler for 30 C when the room is at 6 C or colder, until it is 7 C. While SAT is in control, SAT sends that value (ADR-381). When SAT has given the boiler back, the guard sends it itself (ADR-334).

SAT stops itself when it cannot send commands for five control ticks (`SATcontrol.ino:9894`). This is the safety stop. SAT stays enabled but does nothing until somebody switches it on again. ADR-334 names two hand-backs, a missing outside temperature and a missing flow temperature, and not this stop. So the guard counted SAT as the one in control and waited for it. The room was not protected. With ADR-381 it also got worse to read: a guard that was on stayed "active" on the web page while nothing was sent.

This is rare. On a running gateway one way was found by reading the code: the PIC detection of the telnet menu that gets no answer (`OTGW-Core.ino:1092`). A later start message of the PIC makes commands possible again (`:6952`), and the safety stop stays.

Line numbers are at 87a88d30f, in `src/OTGW-firmware/`.

## Decision

A safety stop of SAT counts as a hand-back for the frost guard, so after it the guard works as with SAT switched off.

1. **Who sends.** After the stop the guard sends CS=30 and CH=1 itself, and CS=0 at 7 C or when the thermostat asks for heat, by the rules of ADR-379.
2. **When.** Once commands are possible again and the CS=0 of the stop has gone out.
3. **A boiler fault.** The guard acts as with SAT off, so also when the boiler reports a fault. The fault stop of ADR-344 does not run after a safety stop, so nothing sends against the guard.
4. **SAT switched on again.** The stop is over, and ADR-381 applies again.

## Decision Contract

### Must

- Feed the safety stop into the owner input of the guard, next to the two hand-back flags.

### Must Not

- Change `satOwnsControlSetpoint()`: commands from outside stay refused while SAT is enabled (ADR-179).
- Clear the safety stop from the guard.

### Exceptions

- **A lost OpenTherm link** stays outside this (ADR-334): without a link no command reaches the boiler.

### Verification

Guideline-level (ADR-080): no gate of its own; host tests are the check. `tests/test_sat_frost_sat_on_3780.py`, class `AfterASafetyStop`: with a warm room the guard stops, with a cold room it sends 30 C and repeats it, and at 7 C it sends CS=0. otgw-dev-2 reports these tests red on the code before and green with the fix. A third test covers point 3: a boiler fault that starts while the guard is on after the stop does not end it, and only CS=30 and CH=1 go out (e41e9b55d, reported green). A guard that starts while the fault is already there has no test of its own. Nothing has run on a gateway.

## Alternatives Considered

- **Correct only the text on the page.** The house would stay without frost protection until somebody switches SAT on again.
- **Leave it for a later release.** Offered to Robert; the choice was to repair it now.
- **Keep the guard off while the boiler reports a fault.** With SAT switched off the guard also acts then (ADR-344). A second rule for this rare case costs code and gives little.
- **End the safety stop by itself when commands work again.** That changes when SAT regulates, which is a larger decision.

## Consequences

**Positive:**

- The gateway protects the house after a safety stop too.
- The page no longer says "active" for good while nothing is sent.

**Negative:**

- As long as no command can be sent, a guard that was on is still shown as "active", because the CS=0 of the stop has not gone out yet.
- After a safety stop the guard can ask for heat from a boiler that reports a fault, as it can with SAT off.

## Open Questions

- [x] Robert: accept this text? DECIDED: yes, on 2026-12-26 at 21:36 (2026-12-26T20:36:52Z): '1 ja 2 ja' (1 yes, 2 yes). The behaviour is Robert's choice, interactive at 21:27: "Nu repareren (Recommended)". Point 3, the boiler fault, was put to Robert separately and is in the yes.

## Related Decisions

- **ADR-334**: amended. Its owner input gets the safety stop as a third hand-back.
- **ADR-379** and **ADR-381**: unchanged. They say "has handed the boiler back"; this ADR says that a safety stop is one.
- **ADR-344**: unchanged. It is about a fault during the other two hand-backs.

## References

- TASK-3780, commit 87a88d30f.
- `SATcontrol.ino:3313`, `:3315`, `:3359`, `:9330`, `:9894`.

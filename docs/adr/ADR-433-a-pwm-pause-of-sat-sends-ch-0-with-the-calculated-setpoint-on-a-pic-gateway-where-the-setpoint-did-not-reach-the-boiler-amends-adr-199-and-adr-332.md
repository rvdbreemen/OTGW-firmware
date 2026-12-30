---
id: "ADR-433"
title: "A PWM pause of SAT sends CH=0 with the calculated setpoint on a PIC gateway where the setpoint did not reach the boiler (amends ADR-199 and ADR-332)"
status: "Accepted"
date: "2026-12-30"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-199"
  - "ADR-332"
topics:
  - "sat"
  - "pwm"
  - "control setpoint"
  - "opentherm"
aliases:
  - "TASK-3945"
  - "GitHub issue 709"
  - "option A of entry 708"
components:
  - "SAT PWM pause"
  - "SAT control setpoint delivery watch"
symbols:
  - "satControlLoopRun"
  - "satAskedCS"
  - "satCsDeliveryWatch"
  - "bCsNotDeliveredSeen"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-433 A PWM (pulse width modulation) pause of SAT sends CH=0 with the calculated setpoint on a PIC gateway where the setpoint did not reach the boiler (amends ADR-199 and ADR-332)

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
    reason: "Accepted by Robert by Discord DM 1587908064584147035: \"Q13: ADR 433 Accepteren, optie A dus.\""
    changed_via: adr-kit lifecycle
```

## Context

Terms: SAT (Smart Autotune Thermostat), PWM (pulse width modulation: SAT heats in bursts with pauses in between), CS (control setpoint: the water temperature that SAT asks for), CH (central heating, here the bit that allows heating), PIC (the microcontroller on the Original OTGW (OpenTherm Gateway)), MsgID (the number of an OpenTherm message; MsgID 1 carries the control setpoint).

In a PWM pause SAT sends CH=0 with CS=10 (ADR-199, Decision point 2). ADR-332 repeats that the 10 of a pause is never raised.

On a gateway with a PIC, SAT cannot send MsgID 1 by itself. The PIC puts the value of SAT in the MsgID 1 message of the thermostat. When the thermostat stops sending that message, the boiler keeps the last value it got. In GitHub issue #709 that went wrong: the thermostat stopped sending MsgID 1, the 10 of a pause stayed in the boiler, and in the next burst the boiler got permission to heat with a setpoint of 10. The house stayed cold.

The gateway already sees this. The watch of TASK-3601 fires when SAT holds CH=1 with a CS of 8 or more in gateway mode on a PIC, and no MsgID 1 went to or came from the boiler for 120 seconds. Until now that only gave a warning.

Code references are to symbols in `src/OTGW-firmware/SATcontrol.ino`. The change of TASK-3945 was read as an uncommitted diff on origin/dev 3f6dcf95f, 2026-12-30.

## Decision

On a PIC gateway where the setpoint once did not reach the boiler, SAT sends CH=0 with the calculated setpoint in a PWM pause, instead of CH=0 with CS=10.

**Decision Maker:** Sergeant D (SAT design owner) chose option A on 2026-12-26, entry 708 of the private register of SAT decisions. Robert van den Breemen chose the same and accepted the risk below on 2026-12-29. The details in points 2 to 5 are by Agent: Claude, in TASK-3945 and its review.

1. **When.** From the moment that the watch of TASK-3601 fires for the first time. That moment sets a marker. The first pause that caused the trouble is not prevented; the ones after it are.
2. **How long the marker stays.** Until SAT stops for good (switched off, a takeover over MQTT (Message Queuing Telemetry Transport) that ends, a safety stop) or the gateway restarts. It is not saved.
3. **An automatic hand-back does not clear it.** When SAT gives control back for a while because the OpenTherm link, the outside temperature or the flow temperature is gone, and takes it again by itself, the marker is still there. The thermostat is the same one, so the next pause would go wrong again.
4. **The marker also stays when MsgID 1 comes back.** The thermostat can stop again at any time.
5. **A pause stays a pause for the rest of SAT.** The boiler status shows it as every other pause, and the next burst does not start from the setpoint of the pause. In the SAT simulation the pause keeps its 10.

Entries 5 and 230 ask for the 10 in a pause. Entry 708 changes them for this one case.

## Decision Contract

### Must

- Send CH=0 in every PWM pause, with or without the marker.
- Set the marker only from the watch of TASK-3601, so never on an OTGW32: there the gateway sends MsgID 1 itself.
- Keep the marker through a hand-back after which SAT resumes by itself.
- Show the marker in the log line of the watch, so that a capture explains why a pause carries a higher setpoint.

### Must Not

- Change the stop on a boiler fault: that stays CH=0 with CS=10 (entry 606).
- Change the 10 of the cold cutoff, the summer pause and closed valves.
- Change a pause on a gateway without the marker.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080), with these tests as the gate:

- `tests/test_sat_pwm_pause_cs_3945.py`, on the real code. On the code before the change the pause sends 10.0 where 31.8 is calculated (seen on 2026-12-30). It also covers a hand-back after which SAT resumes, SAT that is switched off, a boiler fault, and a pause without the marker.
- `tests/test_sat_cs_delivery.py` for the watch itself.
- An Original OTGW with a thermostat that stops sending MsgID 1 (TASK-3945, criterion 4). Not done yet.

## Alternatives Considered

- **Keep CS=10 in every pause.** This is the rule of ADR-199 and it is right for a boiler that gets every message. On this gateway the 10 can stay in the boiler and block the next burst.
- **Send the calculated setpoint in the pause on every gateway.** Simpler, but it changes the pause for all users because of a few, and it takes away the second safeguard next to CH=0.
- **Only warn.** That was the state since TASK-3601. The user knows why the house is cold, but it stays cold.
- **Clear the marker at every hand-back.** That was in the first version of the change. After a short loss of the OpenTherm link the fault would come back once more.

## Consequences

**Positive:**

- A pause can no longer leave a setpoint of 10 in the boiler on such a gateway, once the marker is set.
- Every other gateway behaves as before.

**Negative:**

- The first time still goes wrong, for at least 120 seconds, and again after each restart.
- The cold cutoff, the summer pause and closed valves still send 10. When the thermostat stops sending MsgID 1 just then, that 10 can still stay behind. So this does not solve issue #709 in every case.

**Risks and mitigations**

- *Risk:* a boiler that ignores CH=0 and looks only at the setpoint can heat during a pause. The case that was discussed is the Intergas Kombi Kompakt HReco 36. *Accepted* by Robert on 2026-12-29: "waiver: dit is het risico dat we bij Interagas accepteren." On 2026-12-30 he was asked about the wider reach, every PIC gateway where MsgID 1 was once missing for 120 seconds while SAT had CH=1, and answered "1. ja, breder." (Discord message 1587814112795299861, passed on by OMP-Coordinator).

## Related Decisions

- **ADR-199**: amended, Decision point 2: the PWM pause sends CH=0 with CS=10, except in this case.
- **ADR-332**: amended on the same point: its rule that the 10 of a pause is never raised gets this one exception. The minimum start setpoint itself does not change.
- **ADR-250**, **ADR-253**: the pause in the tolerance band. That pause sends CH=0 and keeps its own rules.
- **ADR-381**: the frost guard does not act in the off phase of PWM. Unchanged.

## References

- TASK-3945 (this change), TASK-3601 (the watch), TASK-3602 (the question and the accepted risk), GitHub issue #709.
- Register entries 5, 230, 606 and 708.
- The send block of `satControlLoopRun()` (`optionAPause`), `satAskedCS()` for the comparisons with MsgID 1, `satCsDeliveryWatch()`, `satDisable()` in `SATcontrol.ino`; `bCsNotDeliveredSeen` in `SATtypes.h`.

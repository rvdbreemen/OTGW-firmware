---
id: "ADR-374"
title: "A user setting decides how SAT continues after a stop, in PWM or in continuous (amends ADR-323, ADR-338, ADR-347 and ADR-371)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-305"
  - "ADR-323"
  - "ADR-338"
  - "ADR-347"
  - "ADR-371"
topics:
  - "sat"
  - "pwm"
  - "control-mode"
  - "experimental-setting"
aliases:
  - "entry 697"
  - "After a heating stop"
components:
  - "SAT PWM resume"
symbols:
  - "satPwmPauseOnHeaterOff"
  - "satPwmResumeAfterHeaterOff"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-374 A user setting decides how SAT continues after a stop, in PWM or in continuous (amends ADR-323, ADR-338, ADR-347 and ADR-371)

## Status

Accepted, 2026-12-23.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (SAT session)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, typed in the coordinator session at 15:04 on 2026-12-23: \"1. ja 2. ja\". Question 2 was: \"Accepteer je ADR-374 (PWM of continu na een stop), en mag nummer 697 naar het privéregister (OTGW-sat-decisions) worden gepusht?\" Read in that transcript and recorded by Agent: Claude (SAT session)."
    changed_via: adr-kit lifecycle
```

**Decision Maker:** User: Robert van den Breemen (maintainer), register entry 697.

## Terms

- SAT (Smart Autotune Thermostat): the firmware's own boiler controller.
- PWM (pulse width modulation): SAT switches the burner on and off in timed `ON` and `OFF` phases. In continuous mode it sends one setpoint and lets the boiler modulate.
- Stop: SAT stops heating or gives up control and continues by itself later. There are seven: cold cutoff, all valves closed, summer simmer, the boiler fault stop, and the hand-backs to the thermostat for a missing outside temperature, a missing flow temperature and an OpenTherm loss.
- PWM pause: the state of ADR-323. The mode stays PWM during the stop, and the off time is counted from its anchor.

All code lines were opened at commit `de9660e8a` (2026-12-23). `SATcontrol.ino` means `src/OTGW-firmware/SATcontrol.ino`.

## Context

After each of the seven stops SAT continues in PWM when it was in PWM before: ADR-323 (cold cutoff, valves, summer simmer), ADR-338 (outside and flow temperature), ADR-347 (boiler fault) and ADR-371 (OpenTherm loss). Before those decisions it started in continuous.

Which of the two suits a house and a boiler better has not been measured in the field. Robert wants to compare them on the same unit and asked for a setting (TASK-3738). He then decided that the setting counts for all stops, that PWM is the default and that it is experimental (register entry 697).

In the code all seven stops pause PWM through one function, `satPwmPauseOnHeaterOff()` (`SATcontrol.ino:1954`), and every pause ends in one place, `satPwmResumeAfterHeaterOff()` (`:1989`), called from one line in the control tick just before the PWM schedule. So one branch at the end of the pause covers every stop.

## Decision

An experimental user setting decides how SAT continues after a stop that paused PWM: in PWM, which is the default and the behaviour of today, or in continuous mode.

1. **During the stop nothing changes**, whatever the setting is: the same commands, the same pause, the same status and the same saved PWM flag.
2. **The setting is read when the pause ends.** Changing it during a stop counts for that stop.
3. **PWM (default).** SAT does exactly what ADR-323, ADR-338, ADR-347 and ADR-371 say.
4. **Continuous.** On the first control tick with heating on, SAT ends the pause by changing to continuous through `satSetControlMode()`. The setpoint of that same tick is already the continuous one. There is no wait for the off time. The normal rules decide later whether SAT goes back to PWM (ADR-305, ADR-307).
5. **The hourly start counter is kept.** `satPwmReset()` (`:1894`) does not clear it.
6. **SAT logs which way it continued**, and the SAT status shows the setting, so that a recording can be split by setting.

A stop that starts in continuous ends in continuous in both settings. A tolerance-band pause, a hot-water draw and a gateway restart are not stops in this sense and do not change.

This amends ADR-323, ADR-338, ADR-347 and ADR-371: with the setting on continuous, their rule that SAT continues in the paused PWM does not hold. That includes Decision point 5 of ADR-338, where a flame lit by the thermostat goes out until the off time has passed: in continuous there is no such wait. Everything they say about the stop itself stays.

## Decision Contract

Guideline-level (ADR-080): checked by host tests on the real code, no gate in `evaluate.py`.

### Must

- Keep PWM as the default, also for a settings file without the key.
- Branch in one place, where the pause ends.
- Label the setting as experimental in the web UI and in the manual.

### Must Not

- Change what SAT sends or saves during a stop.
- Use the setting for a normal mode switch, a tolerance-band pause, a hot-water draw or a gateway restart.

### Verification

Host tests on the real `SATcontrol.ino`:

- Default: for each of the seven stops the commands and mode changes are the same as before the change.
- Continuous: after each of the seven stops the first heating tick runs in continuous, and the hourly start counter is kept.
- Both settings: a tolerance-band pause, a hot-water draw and a gateway restart behave the same.

## Alternatives Considered

- **Alternative A: only the three normal stops** (cold cutoff, valves, summer simmer). This was our advice, because the fault stop and the hand-backs rest on separate decisions. Robert chose all stops, so one setting has one meaning.
- **Alternative B: the three normal stops and the fault stop.** Not chosen, for the same reason.
- **Alternative C: no setting, keep PWM for everybody.** Rejected: then the two behaviours cannot be compared on one unit.
- **Alternative D: end PWM at the start of the stop instead of at its end.** Rejected: it changes the state during the stop, and a change of the setting during the stop would come too late.

## Consequences

**Positive:**

- Both behaviours can be compared on the same house and boiler.
- One branch covers all stops. Nothing changes for a user who leaves the setting alone.

**Negative:**

- In continuous, SAT can light the boiler sooner after a short stop, because it does not wait for the off time. On a boiler that is too large for the demand this can give an extra overshoot. That is the reason ADR-323 gave for the pause.
- There are two behaviours to test and to support.

**Risks and mitigations:**

- *Risk:* the experimental setting stays forever. *Mitigation:* TASK-3738 asks for a follow-up task that picks one behaviour and removes the setting.
- *Risk:* a support question comes from a unit with the other setting. *Mitigation:* the log and the SAT status show it.

**Not measured:** the number of starts, the burn length and the room temperature per setting in the field.

## Relation to the register entries

By number only; the register is private.

| Entry | Relation |
|---|---|
| 697 | The decision this ADR writes down. |
| 593, 622, 626, 638, 642, 657 | Stay the default. They do not hold on a unit with the setting on continuous. |
| 594, 628 | Hold in both settings: a restart comes back in continuous. |

Entry 697 is Robert's decision. By his word it is not put to Sergeant D.

## Open Questions

- [x] OQ1 (Robert): acceptance. Our advice: accept. - **Answered 2026-12-23 by Robert, recorded by Agent: Claude (SAT session):** typed in the coordinator session at 15:04, "2. ja", to question 2: "Accepteer je ADR-374 (PWM of continu na een stop), en mag nummer 697 naar het privéregister (`OTGW-sat-decisions`) worden gepusht?"

## Related Decisions

- **ADR-323 (PWM pause through a full heating-off)**, **ADR-338 (outside-temperature and flow hand-back)**, **ADR-347 (boiler fault)** and **ADR-371 (OpenTherm loss)**: amended as the Decision says.
- **ADR-305 (every heating start runs in continuous)**: with the setting on continuous its rule 1 also holds after a stop.

## References

- TASK-3738
- `src/OTGW-firmware/SATcontrol.ino:1894`, `:1921`, `:1954`, `:1989`

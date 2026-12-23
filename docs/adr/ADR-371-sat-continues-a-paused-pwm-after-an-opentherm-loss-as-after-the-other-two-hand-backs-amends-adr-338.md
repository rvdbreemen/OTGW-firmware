---
id: "ADR-371"
title: "SAT continues a paused PWM after an OpenTherm loss as after the other two hand-backs (amends ADR-338)"
status: "Accepted"
date: "2026-12-22"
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
  - "ADR-344"
  - "ADR-374"
topics:
  - "sat"
  - "pwm"
  - "hand-back"
  - "opentherm-loss"
  - "control-mode"
aliases:
  - "entry 657"
  - "entry 661"
  - "Q-HANDBACK7"
  - "PWM resume after OpenTherm loss"
components:
  - "SAT OpenTherm-loss resume"
symbols:
  - "satOtLinkStep"
  - "satDisable"
  - "satPwmPauseOnHeaterOff"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-371 SAT continues a paused PWM after an OpenTherm loss as after the other two hand-backs (amends ADR-338)

## Status

Accepted, 2026-12-22.

## Status History

```yaml
status_history:
  - date: 2026-12-22
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-22
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, typed in the coordinator session at 20:05 on 2026-12-22, relayed by the coordinator: \"2. Ja accepteer ADR 371\". Recorded by Agent: Claude (otgw-architect). The question named register entry 657, not the partial difference with entry 79."
    changed_via: adr-kit lifecycle
```

## Terms

- SAT (Smart Autotune Thermostat): the firmware's own boiler controller.
- PWM (pulse width modulation): SAT switches the burner on and off in timed `ON` and `OFF` phases. In continuous mode it sends one setpoint and lets the boiler modulate.
- CS (control setpoint), CH (central heating enable), MM (maximum relative modulation): the three values SAT commands.
- PID (proportional-integral-derivative controller): the part of SAT that corrects on the room temperature.
- Hand-back: SAT stops its own control and sends CS=0, CH=1, MM=T once, so the thermostat's own requests reach the boiler (`satDisable()`). In a pause hand-back SAT stays enabled and resumes by itself.
- OpenTherm loss: no boiler reply for 30 s (`SAT_OT_LINK_LOST_MS`, `SATcontrol.ino:4595`).
- PWM pause: the state of ADR-323. The mode stays PWM, an `ON` phase becomes `OFF` with its anchor at now, an `OFF` phase keeps its anchor (`satPwmPauseOnHeaterOff()`, `SATcontrol.ino:1894`).

All code lines in this ADR were opened at commit `03c9cb576` (2026-12-22). `SATcontrol.ino` means `src/OTGW-firmware/SATcontrol.ino`.

## Context

SAT has three pause hand-backs: a missing outside temperature, a missing flow temperature and an OpenTherm loss. ADR-338 decided that after the first two SAT continues in PWM when it was in PWM before. It left the third one out on purpose, because nobody had been asked: its Must Not and its Exceptions keep the OpenTherm loss as it was, and its open question 2 was deferred.

Robert has answered that question since. Register entry 657 (Q-HANDBACK7 = A): the OpenTherm loss follows the same rule as the other two. Register entry 661 sets release 2.0.0.

What the code does today:

1. **The two other hand-backs keep PWM.** `satRestartStep()` calls `satDisable(persistPid, true)` for the outside temperature (`SATcontrol.ino:4754`) and for the flow temperature (`:4799`). With the second argument set and the mode PWM, `satDisable()` pauses PWM (`:4523-4524`).
2. **The OpenTherm loss ends PWM.** `satOtLinkStep()` calls `satDisable(persistPid)` (`:4636`). The mode becomes `OFF` (`:4525`) and PWM is reset (`:4527`). The first boiler reply only clears the loss flag and the command cache (`:4640-4642`), and the next control tick turns `OFF` into continuous (`:8869`).
3. **A loss also ends a pause that another hand-back started.** `satOtLinkStep()` runs before `satRestartStep()` (`:8791`, `:8794`). When the outside temperature is already missing and the boiler then falls silent, the call at `:4636` ends the PWM that ADR-338 had paused.
4. **A restart of the gateway during the loss can come back in PWM.** `satDisable()` does not save the PWM flag for mode `OFF`, and `satPwmSaveStep()` (`:8800`) is not reached while the link is lost. The saved flag therefore stays on, and `satRestoreControlMode()` (`:4329-4333`) restores PWM at the next start. `tests/test_sat_fault_characterisation_3386.py` pins this in its scenario T9: the flag is 1 during the whole loss and goes to 0 only at the resume. Entry 657 wants continuous here, by the rule of entry 628.

SAT 5.1.0 (Alex Wijn, `9c2fad9`) does the same as entry 657 for a boiler that is not available. The boiler is one of the signals in `_missing_signal()` (`custom_components/sat/demand_control.py:942-956`), the release suspends PWM and leaves it enabled (`heating_control.py:254-259`, `pwm.py:132-144`). ADR-338 cites the same lines with a second reader. It releases after 600 s (`const.py:33`), we after 30 s; that timing is not part of this ADR. Whether "not available" there means the same as "no boiler reply" here was not compared.

## Decision

After an OpenTherm-loss hand-back SAT continues in PWM when it was in PWM before, with PWM paused during the loss, by the same rule and the same code path as the other two hand-backs of ADR-338.

1. **At the loss, in PWM.** The mode stays PWM and PWM is paused. The anchor is the moment of the hand-back, not the last boiler reply. The hand-back commands, the PID reset and the 30 s limit do not change.
2. **At the loss, in continuous.** Nothing changes: SAT resumes in continuous.
3. **At the first boiler reply.** No mode change. The first control tick with heating on ends the pause (`satPwmResumeAfterHeaterOff()`, `:9232`), and the normal schedule decides when the next `ON` phase starts: the off time since the anchor, the hourly start limit and the 180 s minimum `ON`.
4. **A flame the thermostat lit, still burning at the resume before the off time has passed**, goes out until the off time has passed. That is Decision point 5 of ADR-338 (entry 638), which entry 657 applies to this hand-back too.
5. **A gateway restart during the loss** comes back in continuous (entry 628, applied here by entry 657). The pause saves the PWM flag as off in the same pass (`:1902`), so this needs no code of its own. It repairs point 4 of the Context.
6. **A pause that already runs goes on.** When SAT is already handed back for another reason and the link is lost as well, or the flow temperature is still missing when the link returns, the paused PWM and its anchor are kept.

The code change is one argument: `satOtLinkStep()` calls `satDisable(persistPid, true)` at `:4636`. The resume needs no helper of its own, because the pause ends on the control tick and not in the resume branch. The comments that describe the old behaviour (`:4521-4522`, `:4585`, `:8871`) and the tests that pin it change in the same commit.

This amends ADR-338: the words "the OpenTherm-loss hand-back (`bOtLinkLost`, `:4430`)" in its last Must Not, its first Exception, and the line "OpenTherm-loss hand-back from PWM: unchanged" in its Verification no longer hold. The rest of that Must Not stays: the restart hand-back, a switch-off, a safety trip and the fallback lift still end PWM. ADR-305 gets the same exception for this resume as it has for the other two.

## Decision Contract

Guideline-level (ADR-080): checked by host tests on the real code, no gate in `evaluate.py`.

### Must

- Pause PWM at an OpenTherm-loss hand-back that starts in PWM, through the `keepPwm` argument of `satDisable()`.
- Keep the hand-back as it is: CS=0, CH=1, MM=T once, then nothing from SAT until a boiler reply.
- Resume through the existing schedule only.
- Save the PWM flag as off while paused.
- Keep a loss that starts in continuous ending in continuous.
- End PWM when the user switches SAT off, or the takeover after an MQTT (Message Queuing Telemetry Transport) loss is lifted, during the loss. Both call `satDisable()` without the argument (`settingStuff.ino:1328`, `SATcontrol.ino:8456`).

### Must Not

- Add a second pause state, a saved phase, a timer or a time limit on the pause.
- Restore the mode through `satSetControlMode()` or `satRestoreControlMode()` in the resume branch: both start PWM fresh.
- Change the order of the loss hand-back against a boiler fault: the loss hand-back goes out whatever the fault bit says, and the fault stop comes back after the boiler answers (entry 647, ADR-344).

### Exceptions

- An end-of-cycle verdict can still end the pause, as in ADR-338. A burn that was running at the loss is closed at the first pass after the resume (`:8813`), and an `UNDERHEAT_PWM` verdict then switches to continuous (`SATcycles.ino:1041-1052`). Its burn time includes the silent seconds. Before this ADR the mode was `OFF` at that moment, so the verdict had no effect. This stays as it is for all three hand-backs; the implementer runs the case once and writes the result in the task.

### Verification

Host tests on the real `SATcontrol.ino`, red on `03c9cb576` and green after the change:

- PWM in `ON`, link lost: one hand-back, mode still PWM with the phase `OFF` and the anchor at the hand-back; link back before the off time has passed: no `ON` until it has.
- The flag saved during the loss is off, and a restart during the loss comes back in continuous. This is red today when SAT was in PWM.
- Outside temperature missing first, then the link lost, then both back: SAT resumes in the paused PWM.
- Link back while the flow temperature is still missing: a second hand-back, and SAT resumes in the paused PWM when the flow is back.

Green before and after:

- Continuous before the loss: continuous after.
- SAT switched off during the loss, then on again: continuous.
- A fault bit set at the loss: the hand-back goes out, and the fault stop returns after the link is back.

Tests that pin the old behaviour and must be turned around in the same commit:

- `tests/test_sat_pwm_handback_3312.py`: `check_ot_loss_ends_pwm()` and its mutant, which today catches exactly this change.
- `tests/test_sat_fault_characterisation_3386.py`: scenario T9. It says of itself that it pins the behaviour of the day and not a decision.

Bench by otgw-bench-tester, as TASK-3426 asks: the narration shows the pause at the loss and the resume in PWM.

## Alternatives Considered

- **Alternative A: keep it as it is, continuous after an OpenTherm loss.** Rejected by Robert in entry 657.
- **Alternative B: remember the mode at the loss and set it again at the resume.** Rejected: `satSetControlMode()` resets the phase and arms the entry that skips the off wait (`:1876`), so PWM would start fresh. It is also a second mechanism next to a tested one.
- **Alternative C: put the anchor at the last boiler reply.** Rejected: SAT went on commanding the boiler during the 30 s before it declared the loss, and the other two hand-backs use the moment of the hand-back.

## Consequences

**Positive:**

- One rule for all three pause hand-backs.
- A short loss no longer costs the return to PWM by the overshoot rule. In scenario T9 of the host test that took 210 s after the link was back.
- A restart during the loss follows entry 628, which it does not today.

**Negative:**

- After a loss SAT can wait for the rest of the off time before it heats, where it now starts at once in continuous. The wait is the rest of the off time, or longer when the hourly start limit is reached. After a loss that lasted longer than the off time there is no off wait.
- During the loss the status and MQTT show the control mode `pwm` and not `off`. The flag `sat/ot_link_lost` tells that SAT is not in control. The documentation gets one line on this.
- When the gateway starts with a saved PWM flag and the boiler stays silent after the 60 s start silence, today's loss turns the start into continuous. After this change SAT stays in the fresh PWM of the restart and begins with its first `ON` phase. That agrees with entry 594. It was read from the code and not run.

**Not measured:** how often an OpenTherm loss happens while SAT is in PWM in the field.

## Relation to the register entries

By number only; the register is private.

| Entry | Relation |
|---|---|
| 657 | The decision this ADR writes down. |
| 661 | Release 2.0.0. Entry 662 corrects only a line number in its record. |
| 622, 624, 626, 638 | Agree: the rule for the other two hand-backs, extended here. |
| 628 | Agrees in outcome. It was asked about a hand-back in general; entry 657 applies it to the loss. The code of today does not meet it (Context, point 4). |
| 594 | Agrees: a restart starts PWM fresh. |
| 593, 642 | Agree: the same pause. |
| 647 | Agrees: the order against a fault does not change. |
| 39, 47 | Agree on the commands. Entry 47 compares the hand-back with a user switch-off; that holds for the commands and no longer for the PWM state, because a switch-off still ends PWM. |
| 79 | **Differs in part.** The automatic resume and the PID restart stay. The entry also confirmed the behaviour of that time without a code change, and its description of that behaviour includes the PWM reset. Entry 657 is later and changes that part, but does not name entry 79. |

Entry 657 is Robert's decision. Sergeant D was not asked; the entry says he will be told. A later answer of his that differs is a new entry and a new ADR.

## Open Questions

- [x] OQ1 (Robert): acceptance. Our advice: accept. The code follows after TASK-3502. - **Answered 2026-12-22 by Robert, recorded by Agent: Claude (otgw-architect):** typed in the coordinator session at 20:05 on 2026-12-22, relayed by the coordinator: "2. Ja accepteer ADR 371". The question to Robert named register entry 657, not the partial difference with entry 79.

## Related Decisions

- **ADR-338 (paused PWM after an outside-temperature or flow hand-back)**: amended as the Decision says.
- **ADR-305 (every heating start runs in continuous)**: its exception for the hand-back resume now covers three hand-backs.
- **ADR-323 (PWM pause through a full heating-off)**: the mechanism, unchanged.
- **ADR-333 (flow hand-back)** and **ADR-344 (a fault ends a hand-back)**: unchanged.

## References

- TASK-3426 (this change), TASK-3312 (the `keepPwm` argument, Done), TASK-3386 (its acceptance criterion 9 asked this question), TASK-3502 (goes first).
- Register entries 39, 47, 79, 593, 594, 622, 624, 626, 628, 638, 642, 647, 657, 661, 662 (private register, cited by number only).
- `src/OTGW-firmware/SATcontrol.ino`, `SATcycles.ino`, `settingStuff.ino` at `03c9cb576`, lines as cited.
- SAT 5.1.0 at `9c2fad9`, files and lines as cited in the Context.

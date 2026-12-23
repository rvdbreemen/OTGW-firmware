---
id: "ADR-347"
title: "A boiler fault is a fourth full heating-off: the fault stop pauses PWM and sends the configured maximum modulation (amends ADR-323)"
status: "Accepted"
date: "2026-12-12"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-323"
  - "ADR-374"
topics:
  - "sat"
  - "pwm"
  - "boiler-fault"
  - "heating-off"
  - "modulation"
aliases:
  - "fault stop pauses PWM"
  - "fault stop maximum modulation"
  - "fourth full heating-off"
components:
  - "SAT fault stop"
symbols:
  - "satPwmPauseOnHeaterOff"
  - "satPwmResumeAfterHeaterOff"
  - "satSendMM"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-347 A boiler fault is a fourth full heating-off: the fault stop pauses PWM and sends the configured maximum modulation (amends ADR-323)

## Status

Accepted, 2026-12-12. Guideline-level (ADR-080): to be verified by host tests on the real code (TASK-3386), no evaluate.py gate.

Decision maker: Sergeant D (SAT designer) decided the behaviour in register entries 641 and 642; the coordinator
scoped it as an amendment of ADR-323 (2026-12-12); Robert accepts.

## Status History

```yaml
status_history:
  - date: 2026-12-12
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-12
    status: Accepted
    changed_by: Robert
    reason: "Robert, interactive 2026-12-12, item 21 A: yes, both (OTGW-field-data/_comms/robert_dm_answers_2026-12-12.md), accepted by the coordinator 07:50 laptop clock"
    changed_via: adr-kit lifecycle
```

## Context

SAT (Smart Autotune Thermostat) is the heating control in the firmware. PWM (pulse width modulation) switches the burner
on and off in timed `ON` and `OFF` phases. Over OpenTherm SAT sends the CH (central heating) enable bit, the CS (control
setpoint) and MM (the maximum relative modulation level).

**The fault stop today.** While the boiler fault bit is set (MsgID 0, slave status bit 0; only that bit counts, register
entry 645), SAT runs the fault stop of entries 606 and 623 (TASK-3328, release 2.0.0 by entry 625). At ffd7a2dea it sends
CS=10 and CH=0 every tick and returns before the rest of the control loop (`SATcontrol.ino:8660-8671`). Its own comment
says MM and the PWM state are left as they were because they were not decided (`:8656-8659`). So MM stays at the last
value SAT sent, and in PWM the phase and its clock stay as they were.

**ADR-323 (Accepted).** A full heating-off pauses PWM instead of ending it. Its Terms define a full heating-off as a
closed list of three paths: the cold cutoff, all radiator valves closed, and summer simmer. Its Must: keep the mode PWM,
send CH 0, the minimum CS and the maximum modulation while paused, resume only through the normal schedule, and save the
PWM flag as off while paused. The three paths call `satPwmPauseOnHeaterOff()` (`SATcontrol.ino:1838-1866`) at `:8714`
(summer simmer), `:8732` (valves closed) and `:8977` (cold cutoff); ADR-323 cites them at older lines.

**What was decided since.** Sergeant D answered two questions of the fault-stop round with A (register entries 641 and
642, cited by number; the register is private):
- 641: during the fault stop SAT sends the configured maximum modulation, one MM rule for every stop.
- 642: a boiler fault pauses PWM like a full heating-off (entry 593, the decision behind ADR-323): an `ON` phase becomes
  `OFF` with its timer at the start of the fault, after the fault the normal schedule decides, and a restart during the
  fault comes back in continuous.

Neither is built. Built as a task alone, the code would have four heating-off paths while the Accepted ADR-323 lists three.

## Decision

A boiler fault that SAT handles with the fault stop is a fourth full heating-off under ADR-323: the fault stop pauses PWM
with the same helper as the other three paths and sends the configured maximum modulation.

1. **While the fault bit is set** SAT sends CS=10 and CH=0 as today (entries 606, 623) and MM = the configured maximum,
   `settings.sat.iMaxRelModulation`, the value the summer-simmer and valves-closed paths send (`:8719-8721`, `:8735-8737`;
   entry 641, read there as that setting). The raw setting, as the other three paths send today; how entries 21 and 113
   (heat pump, hybrid, Geminox) apply to the stops is not decided by entry 641 and not by this ADR, and a later decision
   on it applies to all four paths alike.
2. **PWM is paused, not ended** (entry 642), through `satPwmPauseOnHeaterOff()`: the mode stays PWM, an `ON` phase becomes
   `OFF` with its anchor at the start of the fault, an `OFF` phase keeps its anchor, and the PWM flag is saved as off in the
   same pass (`:1843`), so a restart during the fault comes back in continuous (entry 594, unchanged).
3. **A fault that starts in continuous** has nothing to pause: the helper's continuous branch resets the PWM state
   (`:1861-1863`), and after the fault the normal start of ADR-305 applies (entry 642, our labelled reading, as ADR-323's
   Must for a heating-off that starts in continuous).
4. **When the bit clears**, the first control tick resumes heating (entry 644, no debounce). In PWM the pause ends in
   `satPwmResumeAfterHeaterOff()` at the first pass that reaches the schedule (`:8911-8913`), and the next `ON` phase waits
   for the off time since the anchor.
5. **Hot water keeps priority** (entry 643, ADR-323 Must "keep the hot-water path"): the hot-water branch runs before the
   fault block, so a fault that begins during a draw gets the stop at the first tick after the draw.

From the acceptance of this ADR, "full heating-off" in ADR-323 reads as four paths: cold cutoff, all valves closed, summer
simmer and the boiler fault stop. ADR-323's text is not edited.

## Decision Contract

### Must

- Pause PWM in the fault stop through `satPwmPauseOnHeaterOff()`, the helper of the other three paths.
- Send CS=10, the configured maximum MM and CH=0 from every tick of the fault stop, in the order of the summer-simmer
  path (`:8719-8721`); the send helpers send on change and repeat as today.
- Keep every ADR-323 Must for the fault path: mode PWM kept, resume only through the normal schedule, flag saved as off
  while paused, a stop that starts in continuous ends in continuous.
- Keep the hot-water branch before the fault block (entry 643) and the resume at the first tick with the bit clear
  (entry 644).

### Must Not

- End PWM at a fault (no `satSetControlMode()` to continuous, no `_pwm_entryPending` on resume).
- Leave MM at the last sent value during the stop.
- Add a delay, debounce or time limit to the pause or its end.
- Treat any status other than MsgID 0 bit 0 as a fault (entry 645).

### Exceptions

- None.

### Verification

- Host tests calling the real control tick of `SATcontrol.ino` (TASK-3386): a fault in an `ON` phase gives `OFF` with the
  anchor at the fault start and the flag saved off; every stop tick sends CS 10, MM at the configured maximum and CH 0; the
  first tick with the bit clear ends the pause and the next `ON` phase waits for the off time; a fault in continuous ends in
  continuous; a restart during the fault comes back in continuous; a draw during a fault runs first. Red on origin/dev
  ffd7a2dea for the MM and pause cases.
- Bench: a fault bit set on the bench unit shows the pause and MM in the telnet narration; if the bench simulator cannot
  set the fault bit, this stays not verified on hardware and is named so in TASK-3386.

## Alternatives Considered

- **Keep today (MM at the last value, PWM frozen).** Option B of both questions; Sergeant D chose A for both (641, 642).
  In PWM on a gas boiler MM would stay 0 during the fault, and a restart during the fault would come back in PWM.
- **End PWM at a fault** (the old heating-off rule of ADR-305, entry 462). Not chosen: entry 642 asks for the pause of
  entry 593, the same rule as the other heating-off paths.
- **A task under the existing ADRs, no ADR.** Not chosen: ADR-323's Terms are a closed list of three paths; four in the
  code would be drift from Accepted text that the README cannot explain.
- **An amendment inside ADR-344** (Proposed, a fault ends a hand-back). Not chosen: ADR-344 decides the order against the
  hand-back and the frost guard (amends ADR-333 and ADR-334); the pause rule of ADR-323 is a second decision and would
  wait on ADR-344's own acceptance.

## Consequences

**Positive:**

- One rule for every stop: the fault stop sends what the other heating-off paths send (entries 12, 21, 220 agree on the
  maximum MM in idle states; entry 505's MM 0 in PWM does not apply, because the paused stop is an idle state).
- In PWM, a fault that clears and sets again quickly starts no extra `ON` phase: the pause keeps the `OFF` anchor and the
  next `ON` phase waits for the off time (our reading of the helper, `:1838-1874`; a flickering fault in continuous still
  toggles CH, as today).
- The fault stop's outputs get an ADR for the first time (entries 606 and 623 had none).
- MM gets the same repair as on the other paths: `satSendMM()` sends on change and resends a value that is 60 s old
  (`SAT_MMCH_REPAIR_MS`, entry 239; `SATcontrol.ino:769-790`), so an MM lost on the bus during a fault (full queue, PIC
  reset) is corrected within about 60 s. Today the stop sends no MM at all.

**Negative:**

- *Risk*: the end-of-cycle verdict at the flame-off of the fault can end the pause in continuous (UNDERHEAT_PWM), as
  ADR-323 Risks describe for the other paths. *Mitigation*: the same as ADR-323: that verdict needs the flow 3.0 C under
  the request for the whole tail, the signal on which the underheat exit (ADR-236, ADR-307) would leave PWM anyway; the
  host tests name whether they cover it.
- *Open point outside this ADR*: entry 641 leaves open how entries 21 and 113 apply to the stops; until a decision, the
  fault stop sends the raw setting like the other three paths. *Mitigation*: one rule for all four paths, so a later
  decision changes one place, not the fault stop alone.
- *Risk*: a restart during a long fault comes back in continuous and leaves PWM. *Mitigation*: decided (entry 642, as
  entry 594); the switch back to PWM follows the normal rules.

## Open Questions

- None.

## Related Decisions

- **ADR-323 (Accepted)**: amended; its full heating-off gains the fault stop as a fourth path.
- **ADR-344 (Proposed)**: a fault ends a hand-back and the frost guard stays off during the fault stop; complementary.
- **ADR-305, ADR-236, ADR-307**: the normal start in continuous and the underheat exit after a fault.
- **ADR-338 (Accepted)**: a paused PWM continues after a hand-back; the same pause pattern.

## References

- `src/OTGW-firmware/SATcontrol.ino` at ffd7a2dea: fault stop `:8656-8671`; pause helper `:1838-1866`; resume `:1869-1874`,
  called at `:8911-8913`; schedule returns while paused `:1480`; summer-simmer and valves-closed sends `:8714-8721`,
  `:8732-8737`; cold cutoff `:8977`.
- Register entries (private, by number): 593, 594, 606, 623, 625, 641, 642, 643, 644, 645.
- Alex Wijn's SAT 5.1.0 (reference, not leading, ADR-292), https://github.com/Alexwijn/SAT/releases, local snapshot
  `other-projects/SAT-develop/` at 9c2fad9: its heater-off branch suspends PWM, sets the minimum setpoint and the
  configured maximum relative modulation (`custom_components/sat/heating_control.py:301-306`), the same three outputs
  as this ADR. Whether 5.1.0 treats a boiler fault as heater-off was not checked.
- Tasks: TASK-3386 (fault-stop follow-up, implements this), TASK-3328 (fault stop), TASK-3255 (pause helper).
- Scoping note: OTGW-architect-evidence/2026-12-12/entries641-642-adr-scope.md (outside the repo).

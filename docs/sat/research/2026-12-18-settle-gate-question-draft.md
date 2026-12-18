# Draft question for Sergeant D: settle gate after a target change (TASK-3575 AC3)

Status: draft, handed to the coordinator for the register check and `docs/sat/decisions/open-questions.md`.
Not posted. The register (`docs/sat/decisions/`) was not reachable in the session that wrote this draft, so the
entry check below rests on the ADR citations of those entries. The coordinator checks it against the register
before the question is queued.

## Recorded decisions this question touches

| Entry | Source in our docs | What it settles | Agrees with the options? |
|---|---|---|---|
| 302-304 | ADR-228 lines 116-125 | warm-up phase (room outside the 0.1 C deadband) and floating phase vote; the coefficient moves only when both agree | yes for A, B and C: a gate removes hours before either phase sees them; the phase veto stays as it is |
| 305 | docs/adr/README.md:926 | a phase without data decides alone | yes: a gate can leave the floating phase empty for a few hours, which this entry already covers |
| 306 | ADR-228 line 140, SATcurveTune.h:43 | overshoot ticks count as warm-up | A agrees fully. B and C take the hours right after a target step out, so part of the warm-up signal that entry 302 wanted to use ("a too-low coefficient shows as a slow warm-up") is no longer seen in those hours. This is the possible conflict; the question asks him exactly this |
| 585 | ADR-320 P4 (line 126) | offset E = mean over the day-parts of the per-part median | yes; the simulation shows that the morning part after a night setback biases E |
| 586, 589 | ADR-320 P8 (line 130) | step clamp(0.8 x abs(E)/g, 0.05, 0.20) | yes, not changed |
| 591 | ADR-320 P1 (line 123) | 12 counted hours | yes; a gate makes the 12 hours take longer to collect |
| 423 | ADR-320 P10 (line 132) | window emptied after a step | yes, not changed |

ADR-230 (floating phase needs one hour to vote) is not touched.

## Message for Discord (one question, plain English)

> **Self-tune and setpoint schedules (Q: settle gate)**
>
> Today the curve self-tune counts every hour, also the hours right after the target changes (a night setback, a preset). The excluded-hour reasons are DHW, sun, PWM, flame off, min modulation, coefficient change, few ticks, no room, diagnostics and SAT off (`SATcurveTune.h:91-95`). A target change is not one of them.
>
> We ran the real tuner code (`satTuneDecideClock`, `SATcontrol.ino:7320-7366`) in a host simulation over 120 days and 5 seeds, with a true coefficient of 1.8 and a start of 1.0:
> - With a constant target the tuner settles in about 4 steps.
> - With 20 C by day and 17 C at night it never settles: 130-186 steps and 90-133 direction changes, swinging between 1.6, 1.8 and 2.0. The morning recovery from 17 to 20 C pushes the flow far above the curve (morning day-part +5 to +11 K), which tilts E upwards; the next days tilt it back. Your warm-up/floating veto (entries 302-306) does not stop it, because during the recovery both phases say "higher".
>
> Options:
> - **A. No gate.** Keep counting every hour; the phase split is meant to absorb the transient. Consequence: with a night setback of 3 K the coefficient keeps moving by +-0.2 (simulated tail sd 0.08-0.13 vs 0.01 with a constant target).
> - **B. Gate in both directions.** After a target change of 0.5 C or more, do not count hours until 2 h have passed AND the room is within 0.3 C of the target (new exclusion reason, like `not_controlling`, `SATcontrol.ino:7875`). Consequence: every schedule settles in 4-5 steps like a constant target; 25-36 % of the hours are not counted, so the 12 counted hours (entry 591) take about one day longer to collect. 4 h instead of 2 h gave no extra benefit.
> - **C. Gate only after a downward step.** Consequence: worse than no gate once there is sensor noise (47-67 steps), because the upward recovery is the hour that tilts E.
>
> Our recommendation: **B** with 2 h and 0.3 C. Does the warm-up signal you wanted to use in entry 302 still come through for you when those recovery hours are left out, or do you want them counted (A)?

## Evidence

- Test: `tests/test_sat_tuner_settle_gate_3575.py` (Ran 2 tests in 51.4 s, OK, 2026-12-18), numbers and limits in the TASK-3575 notes.
- Limits: one plant model, the fixture PI instead of the firmware PID, flame state approximated by the flow floor, synthetic noise, no field data yet (TASK-3575 AC2 open). Resetting the PI integral on a target change (as `satResetControlState()`, `SATcontrol.ino:3746`, does in the firmware) made the hunting worse, not better, and the gate still removed it.

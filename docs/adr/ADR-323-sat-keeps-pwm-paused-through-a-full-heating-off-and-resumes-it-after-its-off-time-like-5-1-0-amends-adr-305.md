---
id: "ADR-323"
title: "SAT keeps PWM paused through a full heating-off and resumes it after its off time, like 5.1.0 (amends ADR-305)"
status: "Accepted"
date: "2026-12-10"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-305"
  - "ADR-307"
  - "ADR-338"
  - "ADR-347"
  - "ADR-371"
  - "ADR-374"
topics:
  - "sat"
  - "pwm"
  - "control-mode"
  - "heating-off"
aliases:
  - "entry 593"
  - "Q-PWMPAUSE1a"
  - "PWM suspend"
  - "ADR-307 item b"
components:
  - "SAT PWM controller"
symbols:
  - "satPwmDisableOnHeaterOff"
  - "satPwmReset"
  - "satSetControlMode"
  - "_pwm_lastUpdateMs"
  - "_pwm_entryPending"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-323 SAT keeps PWM paused through a full heating-off and resumes it after its off time, like 5.1.0 (amends ADR-305)

## Status

Accepted, 2026-12-10. Guideline-level (ADR-080): checked by the host tests of TASK-3255 (`tests/test_sat_pwm_pause_3255.py`), no `evaluate.py` gate.

## Status History

```yaml
status_history:
  - date: 2026-12-04
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal after register entry 593 (Q-PWMPAUSE1a answered B); coordinator orders 14:36 and 14:37"
    changed_via: adr-kit
  - date: 2026-12-10
    status: Accepted
    changed_by: Robert
    reason: "Robert accepted interactively at about 07:54 via the BlueFlame session, relayed by the coordinator: \"A: Nu accepteren (Recommended)\"; release 2.0.0 per his words of 2026-12-04 16:31 (interactive): \"A, in 2.0.0\" (TASK-3255 notes)"
    changed_via: adr-kit lifecycle
```

## Terms

- SAT (Smart Autotune Thermostat): the heating control in the firmware.
- PWM (pulse width modulation): SAT switches the burner on and off in timed `ON` and `OFF` phases instead of modulating continuously.
- CH (central heating) enable bit and CS (control setpoint): what SAT sends the boiler over OpenTherm.
- Full heating-off: SAT turns the boiler off because the requested water temperature is at or below the cold setpoint (cold cutoff), all radiator valves are closed, or summer simmer is on. The short tolerance-band stop and a hot-water draw are not full heating-offs.

## Context

Sergeant D answered B on Q-PWMPAUSE1a, register entry 593 (Discord message 1578394391066705921, 2026-12-04 12:55 UTC): during a full heating-off PWM stays paused; when heating returns, PWM continues once its off time is over, still limited by the starts per hour, as SAT 5.1.0 does. Entry 593 revisits only the heating-off part of entry 462 (2026-11-21, Q-456b B: PWM starts fresh after a restart or a full heating-off). The restart part of entry 462 stands: Sergeant D answered A on Q-PWMBOOT1a, register entry 594 (Discord message 1578407543951335546, 2026-12-04 13:48 UTC; recorded as our reading): PWM starts fresh after a gateway restart, no change.

The basis was a capture count (ADR-307 Verification): 10 captures, 4 testers, 185.8 h; after a full heating-off the boiler went from continuous back to PWM within 10 min in 44 of 52 restarts (median 330 s); the mode before the pause was PWM in 50 of 52.

Our code today (origin/dev `320290e26`, opened 2026-12-04):

- The three full heating-off paths call `satPwmDisableOnHeaterOff()` (`SATcontrol.ino:1825-1835`): summer simmer at `:8638`, all valves closed at `:8656`, the cold cutoff at `:8902`. It sets continuous (`satSetControlMode`), resets the phase (`satPwmReset()`, `:1767-1786`), clears the sustain guards, holds the CS at the minimum and sets the modulation to maximum. A later heating start therefore runs in continuous (ADR-305).
- The tolerance-band stop keeps PWM (CH 0, ADR-250/253) and a hot-water draw keeps PWM. Neither is changed by this ADR.
- Both PWM phases count from one anchor, `_pwm_lastUpdateMs` (`:1238`); the `OFF` phase waits `offTimeMs` from the ON-to-OFF switch, then starts ON within the per-hour limit (`:1645-1668`). `satPwmReset()` keeps the per-hour start counter (comment `:1763-1766`). Entering PWM arms `_pwm_entryPending`, which skips the off wait (`:1237`, `:1808`).

SAT 5.1.0 (`9c2fad9`; second reader otgw-poc-dev, 2026-12-04, confirmed these lines):

- `heating_control.py:302` (heater not ON) and `:258` (boiler released) call `pwm.suspend()` and reset the disable guards; PWM stays enabled.
- `pwm.py:132-143` `suspend()`: an `IDLE` PWM stays `IDLE`; an ON phase becomes `OFF` with the anchor set to the suspend time; an `OFF` phase keeps its anchor. The flame and ignition-wait state is cleared. No time limit.
- `pwm.py:222-225`: `OFF` or `IDLE` to ON only when the off time has passed since the anchor (or from `IDLE`), and not when the starts this hour reached the limit.

## Decision

On a full heating-off SAT pauses PWM instead of ending it. The mode stays PWM; an ON phase becomes `OFF` with its anchor set to now; an `OFF` phase keeps its anchor; an idle PWM stays idle. While paused SAT sends CH 0, the minimum CS and the maximum modulation, as today. When heating returns, the normal PWM schedule decides: the next ON phase starts once the off time since the anchor has passed and the per-hour limit allows it.

Three code places change: the calls at `SATcontrol.ino:8638`, `:8656` and `:8902` go to one new pause helper instead of `satPwmDisableOnHeaterOff()`. The pause helper does what `pwm.suspend()` does plus what the heater-off path must still do (CS minimum, modulation maximum, sustain guards cleared). It does not call `satSetControlMode()` and does not arm `_pwm_entryPending`, so no off wait is skipped.

A gateway restart keeps today's outcome (entry 594). Before this ADR a full heating-off set continuous, so the saved PWM flag was off and a restart during a heating-off came back in continuous. That stays so: while PWM is paused, the saved flag is written as off, and it is written as on again when the pause ends in PWM. The place is `satPwmSaveStep()` (`SATcontrol.ino:4144-4148`), which today saves `mode == PWM` every pass; it saves `mode == PWM && !paused`. `satSavePwmEnabled()` writes only on a change (`:4117-4124`), so this adds two small flash writes per full heating-off (estimate, otgw-architect: about 12 a day at the 6 heating-offs a day of the count).

## Decision Contract

### Must

- Keep the mode PWM through a full heating-off that starts in PWM; send CH 0, minimum CS and maximum modulation while paused.
- Resume only through the existing schedule: off time since the anchor, per-hour start limit, 180 s minimum ON time.
- Keep the tolerance-band stop and the hot-water path as they are.
- Keep a heating-off that starts in continuous ending in continuous (nothing to pause).
- Save the PWM flag as off while paused, so a restart during a pause comes back in continuous (entry 594, no change to the restart outcome).

### Must Not

- Skip the off wait when heating returns (no `_pwm_entryPending` on resume).
- Add a time limit on the pause: entry 593 and 5.1.0 have none.
- Change what happens after a gateway restart (entry 594): no saved phase, no resume in the `OFF` phase as 5.1.0 does.

### Exceptions

- Switching SAT off (`SATcontrol.ino:6414-6416`, mode `OFF`) still ends PWM; it is not a full heating-off in the question that entry 593 answers.

## Alternatives Considered

### Alternative A: keep ending PWM (entry 462, ADR-305 as is)

No code change. Not chosen: Sergeant D chose B (entry 593); the count shows 44 of 52 restarts end in PWM anyway within about 5 min, with a few minutes of overshoot each time.

### Alternative C: pause with a time limit (for example 1 hour)

Would limit the risk after a long heating-off. Not chosen: not in entry 593 and not in 5.1.0; can be asked later if captures show the risk.

## Consequences

**Benefits**

- No continuous overshoot at the restart after a full heating-off: about 6 restarts a day per house in the count.
- Our behaviour matches 5.1.0 on this point, which keeps comparisons simpler.

**Trade-offs**

- ADR-305's "a heating start runs in continuous" no longer holds after a full heating-off from PWM.
- The control-mode narration loses the "PWM ended" line on these paths; it needs a pause and a resume line instead.

**Risks and mitigations**

- *Risk*: after a long heating-off (over 1 hour: 9 restarts in the count, 5 of them went to PWM) the house needs more heat, but the first heating stays in PWM. *Mitigation*: the underheat exit (ADR-236, with the flame gate of ADR-307) brings it back to continuous when the flow stays 3.0 C under the request for 180 s.
- *Risk*: a restart during a pause would restore PWM from the saved flag and start ON without the off wait (`satRestoreControlMode()`, `:4133-4142`, via `satSetControlMode()`, `:1808`), which entry 594 does not want. *Mitigation*: the flag is saved as off while paused (Decision); a host test pauses PWM, runs the save step and checks that the saved flag is off and that a restore comes back in continuous.
- *Risk*: the end-of-cycle verdict at flame off can end the pause. The flame-off that the pause itself causes closes a cycle while the mode is still PWM and the phase is `OFF`, not idle. So the cycle goes through the PWM branch of the classifier (`SATcycles.ino:931-947` at `1afa098b8`). If the tail p90 of flow minus request is at most -3.0 C, the cycle lasted at least 180 s and the tail p50 of the request is not below the cold setpoint, the verdict is UNDERHEAT_PWM. `satCycleApplyEndOfCycle()` (`:1036-1047`) then switches to continuous, and that ends the pause.
  - SAT 5.1.0 (9c2fad9) does the same. `pwm.suspend()` sets the status `OFF` and keeps `enabled` (`pwm.py:132-143`); the cycle is classified with that state (`cycles/tracker.py:121`, `:129`; `cycles/classifier.py:28-32`, `:45-57`; margin -3.0 in `cycles/const.py:11`, 180 s in `const.py:17`); `on_cycle_end()` disables PWM on a PWM UNDERHEAT (`pwm.py:298-306`). This ADR keeps that 5.1.0 behaviour.
  - The host test `tests/test_sat_pwm_pause_3255.py` does not cover this: its water model gives no underheat tail.
  - Bench run of 2026-12-04 on .76 with the simulated flow model, no boiler (evidence `OTGW-field-data/bench-76/2026-12-04_task3255_1afa098/telnet_run1.log`, ledger `_builds/2.0.0-beta.540.md`). Both cuts after a 200 s burn got UNDERHEAT_PWM: valves closed at 18:58:41 and a second cold cutoff at 19:09:09. The pause ended in continuous 72 ms and 61 ms after it began (device clock). The cold cutoff after a 140 s burn (19:04:09) got UNCERTAIN and stayed paused. How often a real boiler shows an underheat tail at a cut is not known: the flow model peaked at 23 C and 25 C.
  - *Mitigation*: an UNDERHEAT_PWM verdict needs the flow at least 3.0 C under the request for the whole tail. That is the same signal on which the underheat exit (ADR-236, ADR-307) would leave PWM after a resume, so continuous is a defensible outcome. A field count (Verification) measures how often it happens on real boilers. A guard that skips the mode action of the verdict while paused is a deviation from 5.1.0 and is added only after Sergeant D answers a follow-up question (Q-PWMPAUSE1b), which is asked only if the count shows the case is common.
- *Risk*: the overshoot switch reacts to the pause. *Mitigation*: a host test that pauses an ON phase and checks the mode and the anchor after the next ticks.

## Verification

- Host tests on the real PWM code: a pause from ON sets `OFF` with the anchor at the pause; a pause from `OFF` keeps the anchor; resume waits the off time; the per-hour limit still blocks; the band and hot-water paths unchanged. Red on `320290e26` (mode becomes continuous), green after.
- A replay or capture check after release: restarts after a full heating-off no longer show a continuous run before PWM.
- A field count on real-boiler tester captures after release: PWM ON phases cut by the cold cutoff or closed valves after at least 180 s of flame, how many of them got UNDERHEAT_PWM (tail p90 of flow minus request at most -3.0 C) and so ended the pause in continuous. Defined in the TASK-3255 notes.

## Open Questions

- [x] Robert: does the exception to ADR-305 go in, and in 2.0.0 or 2.1.0? Recommended: yes, with Sergeant D's B (entry 593); scope is his call.
  Answered by Robert, 2026-12-04, interactive 16:31, relayed by the coordinator and recorded in the TASK-3255 notes: "A, in
  2.0.0". Accepted by Robert on 2026-12-10, interactive at about 07:54 (estimate, BlueFlame relay) in the BlueFlame
  session, relayed verbatim by the coordinator: "A: Nu accepteren (Recommended)". The rest of the bench run (TASK-3255
  AC7) and the field count of the Risks section stay on TASK-3255.
- [x] Q-PWMBOOT1a (restart part of entry 462) — **Answered 2026-12-04 by Sergeant D (entry 594, A; Discord 1578407543951335546):** PWM starts fresh after a restart, no change. Handled in the Decision: the flag is saved as off while paused.

## Related Decisions

- **ADR-305 (start in continuous)**: amended for the first heating after a full heating-off from PWM.
- **ADR-307 (5.1.0 rules for PWM and mode switching)**: this ADR answers its item (b); item (f) is answered by entry 594 (plain restore stays).
- **ADR-250 (tolerance band)**: the band stop keeps PWM, unchanged.
- **ADR-236 (underheat exit)**: the way back to continuous after a resume in PWM.

## References

- Register entries 593, 594, 462 (private register, cited by number only); related entries 12, 517, 542 as listed in the question row.
- `src/OTGW-firmware/SATcontrol.ino:1237-1238`, `:1645-1668`, `:1767-1786`, `:1808`, `:1825-1835`, `:4117-4124`, `:4133-4142`, `:4144-4148`, `:6414-6416`, `:8638`, `:8656`, `:8902` at `320290e26`.
- SAT 5.1.0 `custom_components/sat/heating_control.py:258`, `:302`; `pwm.py:132-143`, `:222-225` at `9c2fad9`; release https://github.com/Alexwijn/SAT/releases.
- Capture count: `OTGW-field-data/_comms/adr307_bf_capture_count_2026-12-04.md`; questions draft `OTGW-field-data/_comms/adr307_bf_questions_draft_2026-12-04.md`.

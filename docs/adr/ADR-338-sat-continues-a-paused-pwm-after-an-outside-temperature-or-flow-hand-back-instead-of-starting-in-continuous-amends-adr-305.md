---
id: "ADR-338"
title: "SAT continues a paused PWM after an outside-temperature or flow hand-back instead of starting in continuous (amends ADR-305)"
status: "Proposed"
date: "2026-12-10"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-305"
  - "ADR-323"
  - "ADR-333"
topics:
  - "sat"
  - "pwm"
  - "hand-back"
  - "control-mode"
aliases:
  - "entry 622"
  - "entry 624"
  - "entry 626"
  - "Q-START1b"
  - "Q-HANDBACK1"
  - "Q-HANDBACK4"
  - "Q-REL1"
  - "PWM resume after hand-back"
components:
  - "SAT hand-back resume"
symbols:
  - "satDisable"
  - "satRestartStep"
  - "satPwmPauseOnHeaterOff"
  - "satPwmResumeAfterHeaterOff"
  - "satSetControlMode"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-338 SAT continues a paused PWM after an outside-temperature or flow hand-back instead of starting in continuous (amends ADR-305)

## Status

Proposed, 2026-12-10. Guideline-level (ADR-080): checked by host tests on the real code (Verification), no gate in `evaluate.py`. Decision on the behaviour: Sergeant D, register entries 622 (Q-START1b = A), 624 (Q-HANDBACK1 = A) and 626 (Q-HANDBACK4 = A: the rule covers both hand-backs). The mechanism below is ours. Release 2.0.0 by entry 627 (Q-REL1 = A), and a restart during a hand-back comes back in continuous by entry 628 (Q-HANDBACK6 = A). Robert chose on 2026-12-11 (option A, Discord DM 1580814774982156431, relayed by the coordinator; entry 633): Sergeant D answers OQ6 first, then this ADR is accepted, and the outside-temperature part is built for 2.0.0 next to the flow part. OQ6 is answered: Sergeant D chose A (entry 638, Q-HANDBACK5 = A), so the condition of OQ5 is met (OQ5 is ticked as condition met, not as a new decision). That answer concerns one sub-case, a flame the thermostat lit that still burns at the resume; it is its own Decision point (5), so the answer changes that point only. Entry 628 leaves the release of the restart case open (entry 627 covered the PWM (pulse-width modulation) resume); the restart behaviour is the same as before this ADR (the saved flag is off). Text refreshed on 2026-12-11 (entries 627 and 628 recorded; Robert's choice; the implementation tasks named); the meaning of the decision did not change.

## Status History

```yaml
status_history:
  - date: 2026-12-10
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Register entries 622 (Q-START1b A) and 624 (Q-HANDBACK1 A); coordinator order 10:08"
    changed_via: adr-kit
```

## Terms

- SAT (Smart Autotune Thermostat): the firmware's own boiler controller.
- PWM (pulse width modulation): SAT switches the burner on and off in timed `ON` and `OFF` phases.
- CS (control setpoint, MsgID 1), CH (central heating enable, MsgID 0 bit 0 of the master status), MM (maximum relative modulation, MsgID 14).
- Hand-back: SAT stops its own control and sends CS=0, CH=1, MM=T once, so the thermostat's own requests reach the boiler (`satDisable()`). A pause hand-back keeps SAT enabled and resumes by itself when the missing input is back.
- PWM pause: the state ADR-323 introduced for a full heating-off. The mode stays PWM; an `ON` phase becomes `OFF` with its anchor set to now; an `OFF` phase keeps its anchor; an idle PWM stays idle (`satPwmPauseOnHeaterOff()`, `SATcontrol.ino:1838`).

## Context

Sergeant D answered A on two questions on 2026-12-10:

- **Entry 622** (Q-START1b = A): after a hand-back SAT continues in PWM if it was in PWM before; the PWM is paused during the hand-back, as during a heating-off. This supersedes the ambiguous "A" of 2026-12-07 (entry 605) for Q-START1. The question as posted (Discord 1580483931235426447, opened in this session) is about the outside-temperature hand-back.
- **Entry 624** (Q-HANDBACK1 = A): after a flow hand-back SAT goes back to the mode it had before, PWM if it was in PWM; the PWM cycle continues where it stopped. The question as posted (Discord 1580484147737010219, opened in this session) is about the flow hand-back of ADR-333.
- **Entry 626** (Q-HANDBACK4 = A): the rule of entries 622 and 624 applies to both hand-backs, the outside-temperature one and the flow one. The question (Discord 1580521524883099792) and the answer (1580545727308890244, posted as a reply to that question) were opened in this session.

Both answers conflict with the letter of ADR-305, which is Accepted:

- rule 1, "Every heating start runs in continuous" (`ADR-305-*.md:128`), and the Must "Start every heating start in continuous mode" (`:172`);
- the Must Not "Enter PWM at a heating start, at boot or when SAT is switched on. The only exception is the restore of a saved PWM flag" (`:194`).

ADR-333 (Proposed) had a Must Not "Restore PWM or a saved mode on resume", which named Q-START1b as the question that would change it through a new ADR. This is that ADR.

What the code does today (origin/dev `19ca0c318`, opened 2026-12-10):

1. **Outside-temperature hand-back.** `satRestartStep()` checks `satOutsideTempFresh()` at `SATcontrol.ino:4529` and hands back once through `satDisable()` (`:4533`). `satDisable()` sets the mode `OFF` (`:4320`) and resets PWM "also when the mode was not PWM" (`:4322`). The resume (`:4541-4546`) only clears the flag and the command cache. The next control tick turns `OFF` into continuous (`:8514-8516`). So every resume starts in continuous, also when SAT was in PWM before.
2. **Flow hand-back.** It does not exist on origin/dev: 0 hits for `bFlowTempMissing` in `SATcontrol.ino`. It exists only on the unpushed lane `lane/sat-close` (`f8427bcb0`, TASK-3036). There the resume sets `_sat_bootTakeover = true` with the comment "the normal start" (`SATcontrol.ino:4585` in that commit), after the same `satDisable()`. So it also resumes in continuous.
3. **The PWM restore of a restart** (`satRestoreControlMode()`, `:4131-4140`, called only at boot, `:6464`) goes through `satSetControlMode()`. That function resets the PWM state and arms `_pwm_entryPending`, which skips the off wait (`:1805-1822`). It starts PWM fresh, which is not "continues where it stopped".
4. **The ADR-323 pause** already does what entry 622 describes ("paused, as during a heating-off"). `satPwmPauseOnHeaterOff()` (`:1838`) keeps the mode PWM. It closes an `ON` phase with the anchor at now and saves the PWM flag as off at once (`:1843`). `satPwmResumeAfterHeaterOff()` (`:1869`, called at `:8865`) ends the pause on the first tick with heating on. After that the normal schedule decides: off time since the anchor, per-hour limit, 180 s minimum `ON`. `satPwmSaveStep()` saves the flag as off while paused (`:4145`).

SAT 5.1.0 (Alex Wijn, `9c2fad9`). First read by otgw-architect; second reader otgw-poc-dev, 2026-12-10, code only, tried to refute it and confirmed it. All lines below were opened at `9c2fad9`:

- **When it releases.** `_missing_signal()` (`demand_control.py:942-956`, `types.py:98-103`) names four signals: boiler unavailable, outside temperature, room temperatures, inside temperature. The flow temperature is not one of them. While a signal is missing, 5.1.0 first holds the last demand. It releases only after `FAIL_SAFE_GRACE_SECONDS` = 600 s (`const.py:33`, `fail_safe.py:54-57`). Our hand-back is immediate (outside temperature) or after 60 s (flow, ADR-333). This ADR does not change that timing.
- **What the release does to PWM.** `_async_release_boiler()` (`demand_control.py:984-991`) resets the PID (proportional-integral-derivative controller) through `reset_control_state()` (`:515-518`) and calls `heating_control.async_release()`. That function calls `self._pwm.suspend()` only on the first call, while the coordinator is not yet released (`heating_control.py:257-259`). `suspend()` never touches `_enabled` (`pwm.py:132-144`), so PWM stays enabled and paused.
- **What the release sends.** It depends on the coordinator. The serial OTGW (OpenTherm Gateway) coordinator sends CS=0 and MM=- (`coordinator/serial/__init__.py:259-265`). The MQTT (Message Queuing Telemetry Transport) OpenTherm coordinator sends CS=0 and MM=T (`coordinator/mqtt/opentherm.py:263-270`). The base class has no thermostat to hand back to and only switches heating off: minimum CS and maximum modulation (`coordinator/__init__.py:389-392`).
- **The way back.** `_resume_control()` updates the curves and the PID and leaves PWM alone (`demand_control.py:993-997`). The next `_apply()` runs `pwm.update()` on the still-enabled PWM (`heating_control.py:266-287`). From `OFF` a new `ON` phase starts once the off time since the last update has passed, within the cycles-per-hour limit (`pwm.py:215-236`).
- **Result.** For the outside-temperature hand-back, 5.1.0 does what entry 622 says: it continues the paused PWM after its off time.
- **Missing flow.** 5.1.0 has no hold and no release for a missing flow temperature. `pwm.update()` sets the status `IDLE` and keeps PWM enabled (`pwm.py:193-199`). An `IDLE` PWM starts `ON` without the off wait (`pwm.py:225`). A counterpart to the flow hand-back of entry 624 is not found in 5.1.0, so no match is claimed for it.

## Decision

A pause hand-back for a missing outside temperature or a missing flow temperature pauses PWM the way a full heating-off does (ADR-323) instead of ending it. When SAT takes control back, it continues in PWM.

1. **At the hand-back, in PWM.** The mode stays PWM and PWM is paused (`ON` becomes `OFF` with the anchor at the hand-back; `OFF` keeps its anchor; idle stays idle). The hand-back itself is unchanged: CS=0, CH=1, MM=T once, then SAT sends nothing of its own, and the PID reset of `satDisable()` stays (5.1.0 resets its PID on a release too, `demand_control.py:984-991` calling `reset_control_state()`, `:515-518`).
2. **At the hand-back, in continuous.** Unchanged: nothing to pause, and the resume runs the continuous start with the start sequence of entries 344, 347 and 348.
3. **At the resume, from a paused PWM.** No mode change and no `satSetControlMode()` call: the first tick with heating on ends the pause (`satPwmResumeAfterHeaterOff()`). The normal schedule then decides when the next `ON` phase starts: the off time since the anchor, the per-hour start limit and the 180 s minimum `ON` (ADR-323). `_pwm_entryPending` is not armed, so no off wait is skipped. A flame the thermostat lit that still burns at the resume, before the off time has passed, is the sub-case of point 5.
4. **A restart during such a hand-back** comes back in continuous. The pause saves the PWM flag as off (`:1843`, ADR-323, entry 594). Sergeant D confirmed it for a hand-back pause in entry 628 (Q-HANDBACK6 = A): after a restart SAT starts in continuous and goes to PWM by the usual rules; no switch time is kept.
5. **Sub-case: a flame the thermostat lit still burns at the resume, before the off time since the anchor has passed (OQ6, answered A, entry 638).** Sergeant D chose option A of Q-HANDBACK5 on 2026-12-11 (Discord 1581022069225951476, a reply to the re-post 1581021837498781818; first post 1580547455299358756). The options as posted:
   - Chosen, A) SAT continues its own paused cycle. The `OFF` phase sends CS 10 with "no relight" (`SATcontrol.ino:1719` at origin/dev `fb2ad9bee`, the same line at `19ca0c318`) and CH 0 through the CH rule `satChEnableDecide()` (`:9012-9014` at `fb2ad9bee`; `:8965-8967` at `19ca0c318`), so that flame goes out until the off time has passed. The next `ON` phase starts when the normal schedule says so (point 3). Points 1 to 4 on their own give this; no new rule. It was our advice, because Q-HANDBACK1 option A says the PWM cycle continues where it stopped.
   - Not chosen, B) SAT ends the pause at once and takes that flame as its next `ON` phase, with no off wait, within the per-hour start limit. No flame is cut; the off time before that `ON` is shorter than the schedule wants. It needs one rule on top of points 1 to 4: SAT checks the flame at the resume and counts that `ON` against the per-hour limit. Entry 426 (Q-1942a, a takeover with the flame burning) may point this way; entry 638 reads the two together: the settled lines of entry 426 stand, and the burning flame it left open is cut in this case.

   Nothing else in this ADR changes with this answer.

The carrier is the existing ADR-323 pause state in RAM. No new saved state, no new timer. For these two hand-backs, `satDisable()` must not set the mode `OFF` (`:4320`) or reset PWM (`:4322`) when the mode is PWM. Otherwise the next tick turns `OFF` into continuous (`:8514-8516`) and the answer is lost. How the two call sites tell `satDisable()` this (a parameter, or the pause called first) is the implementer's choice.

This amends ADR-305 rule 1, its Must "Start every heating start in continuous mode" and its Must Not on entering PWM. A resume after an outside-temperature or flow hand-back from PWM is the third case next to the restart restore (ADR-305 rule 7) and the heating-off resume (ADR-323). Every other heating start still runs in continuous.

## Decision Contract

### Must

- Pause PWM (the ADR-323 pause) at an outside-temperature or flow hand-back that starts in PWM; keep the mode PWM through the hand-back.
- Resume through the existing schedule only: off time since the anchor, per-hour start limit, 180 s minimum `ON`. The flame-lit sub-case follows Decision point 5.
- Keep the hand-back commands as they are (CS=0, CH=1, MM=T once) and send nothing of SAT's own while handed back: the kept PWM state must not make any PWM path send CS, CH or MM.
- Save the PWM flag as off while paused (ADR-323), so a restart during the hand-back comes back in continuous.
- Keep a hand-back that starts in continuous ending in continuous.
- Narrate the pause and the resume, as ADR-323 does for a heating-off.

### Must Not

- Restore the mode through `satSetControlMode()` or `satRestoreControlMode()` on resume: both reset the phase, and `satSetControlMode()` arms `_pwm_entryPending`.
- Arm `_pwm_entryPending` on resume: it would skip the off wait on every resume. Decision point 5 (option A, entry 638) keeps the off wait also for a flame that burns at the resume.
- Add a time limit on the pause (entries 622 and 624 name none; ADR-323 has none).
- Change the OpenTherm-loss hand-back (`bOtLinkLost`, `:4430`), the restart hand-back, a switch-off, a safety trip or the fallback lift: they keep the mode `OFF`, the PWM reset and the resume in continuous.

### Exceptions

- The OpenTherm-loss hand-back is the same `satDisable()` pause with SAT still enabled (`:4424-4431`), but neither question asked about it. It stays as today until Sergeant D answers (Open Questions).
- An end-of-cycle verdict can still end the pause. ADR-323 recorded that a flame-off classified as `UNDERHEAT_PWM` switches to continuous (`satCycleApplyEndOfCycle()`). The same can happen at a hand-back. This is 5.1.0 behaviour and stays.

### Verification

- Host tests on the real code, red on `19ca0c318` and green after, in the style of `tests/test_sat_pwm_pause_3255.py`:
  - PWM in `ON`, outside temperature goes stale: one hand-back (CS=0, CH=1, MM=T), nothing else sent while handed back, mode still PWM with the phase `OFF` and the anchor at the hand-back.
  - Outside temperature back before the off time has passed, no flame burning: no `ON` until the off time since the anchor has passed; after it, `ON` within the per-hour limit.
  - The flame-lit sub-case of Decision point 5: one test for option A, which Sergeant D chose (entry 638): the case above with the flame burning gives CS 10 and CH 0 at the resume.
  - The same two cases for the flow hand-back (on the TASK-3036 code).
  - Continuous before the hand-back: continuous after, with the start sequence.
  - OpenTherm-loss hand-back from PWM: unchanged (mode `OFF`, resume in continuous).
  - Restart during a hand-back from PWM: saved flag off, the restore comes back in continuous.
- Bench through otgw-bench-tester with the SAT simulator: one outside-temperature hand-back from PWM, narration shows the pause and the resume.

## Alternatives Considered

- **Alternative A: always continuous after a hand-back (ADR-305 as is, option B of both questions).** Rejected by Sergeant D in entries 622 and 624.
- **Alternative B: save the mode and restore it through the restart path (`satRestoreControlMode()`).** Rejected: that path resets the phase and skips the off wait (`:1805-1822`). It starts PWM fresh and does not continue it where it stopped, as entry 624 says. Flash writes are no argument either way: the chosen pause also writes on every hand-back and resume (Consequences, Negative).
- **Alternative C: a separate snapshot of the PWM phase, restored on resume.** Rejected: the ADR-323 pause already keeps the phase, the anchor and the per-hour counter, and its resume path is tested (TASK-3255). A second copy is more state for the same result.

## Consequences

**Positive:**

- One pause rule for a full heating-off and for the two input hand-backs, as Sergeant D asked ("as during a heating-off").
- Matches 5.1.0 for the outside-temperature case (second reader confirmed, see Context). For the flow hand-back 5.1.0 has no counterpart.
- No new saved state and no new timer.

**Negative:**

- ADR-305's "every heating start runs in continuous" gets a third exception. Readers of ADR-305 need the README note.
- The flame-lit sub-case (Decision point 5) is decided as option A (entry 638): a resume can cut a flame the thermostat lit, until the off time has passed. The case needs a hand-back from PWM, a flame lit by the thermostat and a resume before the off time has passed.
- A flapping hand-back (ADR-333 Consequences) now re-enters a paused PWM each time instead of continuous. The per-hour start limit still bounds the starts.
- Flash writes per flap: every hand-back and resume repeats them. Read from the code at `lane/sat-close2` `3f51d76d9`, not measured:
  - At the hand-back, in `satDisable()`:
    - the PWM flag file off, through `satPwmPauseOnHeaterOff()` calling `satSavePwmEnabled(false)` (`:1843`). It is a direct LittleFS write on the loop task (`:4158-4166`), only when the saved flag was on, so only from an unpaused PWM;
    - the PID state file, `satSavePidState()` (`:4381`), only when `persistPid`, which needs a room reading and NTP (Network Time Protocol) time (`:4632`);
    - the energy file, `satSaveEnergyState()` (`:4382`);
    - the estimated-energy file, `satSaveEstimatedEnergy()` (`:4383`).
    The last three go through the fsWriter task (`:4056`, `:4203`, `:4233`). `satHCRReset()` (`:4384`) clears RAM (random-access memory) only (`SATcycles.ino:1622-1630`).
  - After the resume: the PWM flag file on, through `satPwmSaveStep()` (`:8556`, `:4186-4189`) on the first pass with the pause ended.
  - Per flap from PWM that is up to 5 file writes; from continuous, up to 3. The outside-temperature hand-back (`satRestartStep()`, same `satDisable()`) writes the same set. A flapping ID25 repeats this per flap. Mitigation: the hand-back count (`iFlowHandBacks`) and the narration show a flap rate in a capture; a write limit only on that evidence.
- While handed back from PWM, the control mode shown in the status and over MQTT is `pwm`, not `off`. The flags `outside_temp_missing` and `flow_temp_missing` say SAT is not in control. The docs for those fields need one line.
- The ADR-323 verdict risk carries over (Exceptions). Whether the cycle tracker classifies a flame-off during the hand-back is for the implementer to check and state in the task.

**Ordering:**

- A boiler fault is evaluated before the flow hand-back; the fault stop (TASK-3328) lands first, or in the same build with an explicit fault-first check (delivery order set by the coordinator, 2026-12-10). Reason: the loop calls `satRestartStep()` and returns before its fault check (`SATcontrol.ino:8444` and `:8618` on origin/dev `034f45d48`; `:8488` and `:8662` on `lane/sat-close` `f8427bcb0`), and no hand-back branch in `satRestartStep()` reads the fault bit (outside temperature `:4529-4535` on `034f45d48`; flow `:4566-4580` on `f8427bcb0`). Shipped alone, a fault together with a missing flow would hand the boiler back instead of stopping it, against entry 623 (no hand-back while the fault bit is set).
- A fault goes before the outside-temperature hand-back: decided by entry 629 (Q-FAULTORDER1 = A), built with TASK-3328 (`satRestartStep()`, the fault test at `SATcontrol.ino:4569` on origin/dev `58763b1e3`). Whether a fault also goes before the OpenTherm-loss hand-back is not decided (entry 623 gap a, entry 630); it goes to Sergeant D as Q-FAULTOTLOSS1 (TASK-3386 AC6). What SAT does when a fault starts after a hand-back is Q-FAULTORDER2, asked and not answered. This ADR assumes neither.

## Open Questions

- [x] OQ1 (Sergeant D, through BlueFlame): the scope. Resolved by entry 626 (Q-HANDBACK4 = A, both): the rule covers the outside-temperature hand-back and the flow hand-back. Question 1580521524883099792; answer 1580545727308890244, a reply to it (reply link read back from Discord in this session).
- [x] OQ2 (Sergeant D, through BlueFlame): does the OpenTherm-loss hand-back (`:4424-4431`) follow the same rule? Neither question covered it. Until answered it stays as today (continuous after the loss). Our advice: ask only if it matters in the field; an OpenTherm loss is rare and the boiler state after it is unknown. — **Answered 2026-12-11 by Agent: Claude (otgw-architect):** Deferred, outside this ADR (coordinator decision 2026-12-11): the OpenTherm-loss hand-back stays as today in 2.0.0 (mode `OFF`, PWM reset, resume in continuous; see the Must Not and the Exceptions), with no behaviour change. The question goes with TASK-3386 (fault-stop follow-up; its milestone is open with Robert). TASK-3386 AC6 carries the OpenTherm-loss hand-back against a fault, not this resume-mode question, so it is added there before it is asked.
- [x] OQ3 (Sergeant D or Robert): release for entries 622, 624 and 626: 2.0.0 or 2.1.0. Asked as Q-REL1 (Discord 1580545799241207882; A = 2.0.0, B = 2.1.0). A reply from Sergeant D followed without a reply link (1580545901640810570); the register does not record it yet, so OQ3 stays open. — **Answered 2026-12-11 by Agent: Claude (otgw-architect):** Release 2.0.0, betas and the stable 2.0.0: register entry 627 (Sergeant D, Q-REL1 = A, a reply-linked answer of 2026-12-10). The earlier unlinked reply stays unresolved and is not used.
- [x] OQ4 (Sergeant D, through BlueFlame): a restart during a hand-back from PWM comes back in continuous (Decision point 4, our interpretation of entry 594). Question draft below. — **Answered 2026-12-11 by Agent: Claude (otgw-architect):** Option A: a restart during a hand-back from PWM comes back in continuous, then PWM by the usual rules; no switch time is kept. Register entry 628 (Sergeant D, Q-HANDBACK6 = A, 2026-12-10). Decision point 4 holds as written.
- [x] OQ6 (Sergeant D, through BlueFlame): a resume into a paused PWM `OFF` phase while the thermostat still has the flame burning. Decision point 5 holds both options; the answer picks one and changes only that point. Entry 426 (Q-1942a = A, "continue as before, no start", a takeover with the flame burning) could instead mean "keep the flame burning". Entries 622 and 624 do not say which wins, and entry 622 leaves the comparison with entry 426 open. Our advice: the paused cycle wins (it is what "the PWM cycle continues where it stopped" in Q-HANDBACK1 option A says), but it needs his word. Question draft below. Posted to Sergeant D as Q-HANDBACK5 on 2026-12-10 (Discord 1580547455299358756, options A and B as in the draft below); no answer is recorded. The register queue still lists it as queued, which is out of date. His answer is recorded here with its entry number once it is in the register; acceptance follows then (OQ5). — **Answered 2026-12-11 by Agent: Claude (otgw-architect):** A. Sergeant D replied "A" on 2026-12-11 at 18:57:15 UTC to the re-post of Q-HANDBACK5 (Discord 1581022069225951476, a reply to 1581021837498781818; the reply link was read back through the Discord REST API by the coordinator; register entry 638). SAT continues its own paused cycle and the flame goes out until the off time has passed; Decision point 5 states it.
- [x] OQ5 (Robert): acceptance, after OQ6 (OQ3 is answered by entry 627). Robert chose A on 2026-12-11 (Discord DM 1580814774982156431): accept once the OQ6 answer is in the register. Implementation: the outside-temperature part is TASK-3312 (milestone 2.0.0; it was opened on 2026-12-07 for Q-START1, so an earlier note here that no task existed was wrong; entry 633 still reads a new task, and naming TASK-3312 instead is the coordinator's call), the flow part is TASK-3036. Both change `satDisable()` and use the ADR-323 pause, so they are built and benched together. Their PWM-resume code lands no earlier than this ADR's acceptance; until then ADR-305 rule 1 stands. — **Answered 2026-12-11 by Agent: Claude (otgw-architect):** condition met, no new decision by Robert. His option A (Discord DM 1580814774982156431, entry 633) was to accept once the OQ6 answer is in the register. OQ6 is answered A by entry 638, which is in the register, also at the register commit ce7190c that the firmware repository points to; the text update that entry 633 asks for is in this ADR (Decision point 5).

### Question drafts for BlueFlame (OQ6 and OQ4)

Drafts only, in plain English for Sergeant D. BlueFlame assigns the question ids, adds the mention and the release question, and posts them in the order the coordinator decides. Every fact in them is cited in this ADR (Context, Decision, Consequences).

Where they stand (2026-12-11): OQ4 was asked as Q-HANDBACK6 and answered A (entry 628); its draft stays for the record. OQ6 was posted as Q-HANDBACK5 on 2026-12-10 (Discord 1580547455299358756), re-posted on 2026-12-11 and answered A (entry 638); its draft stays for the record.

Draft for OQ6 (a resume that cuts a thermostat flame):

```text
While SAT has handed the boiler back, the thermostat can light the flame itself.
With your answers on Q-START1b and Q-HANDBACK1, SAT takes control back in its paused PWM, and if the PWM off time has not passed yet, SAT turns that flame off until it has.
On Q-1942a (a takeover while the flame is burning) you chose "continue as before, no start", which could also mean that SAT should keep a burning flame.

A) SAT continues its own paused PWM cycle. Consequence: a flame the thermostat lit goes out at the takeover when the off time has not passed; the PWM rhythm stays as it was before the hand-back.
B) If the flame is burning at the takeover, SAT ends the pause at once and takes that flame as its next ON phase (no off wait), within the starts-per-hour limit. Consequence: no flame cut at the takeover; the off time before that ON phase is shorter than the PWM schedule wants, and it needs one new rule.

Our recommendation: A. It is what your answer on Q-HANDBACK1 says ("the PWM cycle continues where it stopped"), it needs no new rule, and the case is rare: a hand-back while SAT is in PWM, plus a flame lit by the thermostat, plus a takeover before the off time has passed.

Your choice, please: A or B?
```

Draft for OQ4 (a gateway restart during a hand-back from PWM):

```text
If the gateway restarts while SAT has handed the boiler back from PWM, SAT has to choose its mode at the next start.
During the hand-back the saved PWM flag is off, the same as during a heating-off pause, so after the restart SAT starts in continuous.
For restarts you chose that PWM starts fresh and no switch time is saved (Q-PWMBOOT1a); a restart during a heating-off pause already comes back in continuous.

A) The same as a heating-off pause: after a restart during a hand-back SAT starts in continuous. Consequence: nothing new is saved; SAT can go to PWM again later by the usual rule (60 seconds with the flow 3 C or more above the request, or the end-of-cycle verdict).
B) SAT comes back in PWM after the restart if it was in PWM before the hand-back. Consequence: the PWM flag stays saved as on during a hand-back; after the restart PWM starts fresh with an ON phase at once (no off wait), because the paused cycle itself is not saved.

Our recommendation: A. It is the same rule as for a heating-off pause, it saves nothing new, and a gateway restart during a hand-back is rare.

Your choice, please: A or B?
```

## Related Decisions

- **ADR-305 (start in continuous)**: amended: rule 1, its Must on the start and its Must Not on entering PWM get a third exception.
- **ADR-323 (PWM pause through a full heating-off)**: the pause mechanism this ADR reuses; unchanged.
- **ADR-333 (flow hand-back, Proposed)**: its resume rule follows this ADR (its Must Not on the PWM restore is replaced by a pointer here).
- **ADR-236 (underheat exit)**: the way back to continuous after a resume in PWM, unchanged.

## References

- Register entries 594, 605, 622, 624, 626, 627, 628, 633, 638, 426, 344, 347, 348 (private register, cited by number only).
- Discord #dev-sat-mqtt questions: Q-START1b 1580483931235426447, Q-HANDBACK1 1580484147737010219 (opened 2026-12-10), Q-HANDBACK5 1580547455299358756 (opened 2026-12-11), its re-post 1581021837498781818 and Sergeant D's answer 1581022069225951476 (entry 638).
- `src/OTGW-firmware/SATcontrol.ino` at origin/dev `19ca0c318`: `:1719`, `:1805-1822`, `:1838`, `:1843`, `:1869`, `:4131-4140`, `:4145`, `:4297`, `:4315`, `:4320`, `:4322`, `:4424-4431`, `:4529`, `:4533`, `:4541-4546`, `:6464`, `:8514-8516`, `:8865`, `:8965-8967`.
- `src/OTGW-firmware/SATcontrol.ino` is unchanged between `19ca0c318` and origin/dev `034f45d48` (`git diff --stat` empty, 2026-12-10), so those lines hold at `034f45d48`; Ordering cites `:4529-4535`, `:8444`, `:8618` there and `:4566-4580`, `:8488`, `:8662` on `lane/sat-close` `f8427bcb0`.
- `src/OTGW-firmware/SATcontrol.ino` at `lane/sat-close` `f8427bcb0` (unpushed): `:4585`.
- `src/OTGW-firmware/SATcontrol.ino` at origin/dev `fb2ad9bee` (opened 2026-12-11 for Decision point 5): `:1719` (`OFF` phase, no relight), `:9012-9014` (CH rule, `satChEnableDecide()`).
- SAT 5.1.0 `custom_components/sat/heating_control.py:254-264`, `:266-287`; `demand_control.py:515-518`, `:942-956`, `:984-997`; `pwm.py:132-144`, `:193-199`, `:215-236`; `types.py:98-103`; `const.py:33`; `fail_safe.py:49-60`; `coordinator/__init__.py:378-392`; `coordinator/serial/__init__.py:259-265`; `coordinator/mqtt/opentherm.py:263-270` at `9c2fad9`. Second reader: otgw-poc-dev, 2026-12-10.
- TASK-3036 (flow hand-back), TASK-3312 (outside-temperature PWM resume), TASK-3255 (ADR-323 pause).

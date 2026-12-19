---
id: "ADR-350"
title: "SAT cold cutoff of a heat pump waits for 600 s of burn and of a hybrid for 180 s, a gas boiler keeps acting at once (amends ADR-305 decision 8)"
status: "Proposed"
date: "2026-12-12"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
format: "canonical"
topics:
  - "sat"
  - "cold-cutoff"
  - "heat-pump"
  - "minimum-burn"
aliases:
  - "heat pump cold cutoff"
  - "Q-HPCOLD1"
components:
  - "SATcontrol"
  - "SATchEnable"
symbols:
  - "satColdCutActive"
  - "satChEnableDecide"
  - "satMinBurnMs"
  - "satColdCutoffLatched"
context_scope: "selective"
---

<!-- markdownlint-disable MD025 -->

# ADR-350 SAT cold cutoff of a heat pump waits for 600 s of burn and of a hybrid for 180 s, a gas boiler keeps acting at once (amends ADR-305 decision 8)

## Status

Proposed, 2026-12-12; revised 2026-12-19 (fresh reader: arming order, CH guard, source gate, hot-water exit, stale lines; Sergeant D answered Q-HPCOLD3-1 with B, register entry 687: continuous mode sends today's computation during the wait; he also answered Q-HPCOLD3-2 with A, register entry 688: a cutoff already latched at start, hand-back or reboot acts at once; both questions came from the fresh reader and no open point for him is left; Q-HPCOLD2-4 decided without his answer under the 24 hour rule, SD-AUTO-20261219-01, register entry 686: our advice, open to his correction); revised 2026-12-17 (ADR-343 is Accepted since 2026-12-17, line numbers refreshed for the symbols named below, the open points are numbered Q-HPCOLD2-1 to 4 under the 24 hour rule of register entries 678 and 679). Guideline-level per ADR-080 for now: the host test `tests/test_sat_cold_cut_min_burn.py` checks it once the code task adds the heat pump cases; it is not wired into evaluate.py. This ADR amends two Accepted ADRs for the heat pump and the hybrid only (the file name says heat pump because it predates register entry 684): ADR-305 decision 8, third bullet (the cold cutoff acts at once) and its Must "End PWM (pulse width modulation) on the tick the cold cutoff comes" (ADR-305 Decision Contract), and ADR-199 decision point 2 (the CH rule of `satChEnableDecide`, "requested setpoint at or below the cold setpoint gives CH=0", `ADR-199-...md:132`). Decision on the behaviour: Sergeant D (register entry 667, option B, release 2.0.0). Robert decided on 2026-12-12 (interactive, 21:07, register entry 669; he chose the recommended option "yes, in 2.0.0") that the rule ships in 2.0.0 and that it narrows his own entry 519 and ADR-305 decision 8 for the heat pump; that is not an acceptance of this ADR. Sergeant D answered three of the four open points on 2026-12-18 (register entries 682, 683, 684, cited by number): Q-HPCOLD2-1 A (the previous control setpoint (CS) is sent during the wait, CH stays 1; asked for PWM, see Q-HPCOLD3-1 for continuous mode), Q-HPCOLD2-2 A (the burn counts from the moment this flame lit, the flame-on edge of the cycle tracker, PWM (pulse width modulation) and continuous alike), Q-HPCOLD2-3 B (a hybrid waits too, 180 s of burn, against our recommendation; a gas boiler still cuts at once). Q-HPCOLD2-4 (what ends the wait early; posted to him 2026-12-18 10:08 UTC, narrowed to a hot-water draw and a dark flame; a boiler fault and SAT off keep their own rules) got no answer within 24 hours and is decided with our own advice, option A, as SD-AUTO-20261219-01 (register entry 686; told to him in #dev-sat-mqtt on 2026-12-19). It is our advice and not his decision: he can correct it, his answer then beats it and this ADR follows it. The Musts that depend on it are marked "advice". The mechanism (Decision points 1 to 4) is a proposal of the architect, requested by the coordinator on 2026-12-12; the readings in it are ours, not his words. Not changed by this ADR: the band stop of ADR-343.

## Status History

```yaml
status_history:
  - date: 2026-12-12
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-17
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Revised, ADR-343 Accepted, line numbers refreshed, open points numbered Q-HPCOLD2-1 to 4
    changed_via: adr-kit
  - date: 2026-12-19
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Revised, answers of entries 682, 683, 684, Q-HPCOLD2-4 decided under the 24 hour rule (entry 686), fresh reader findings, Q-HPCOLD3-1 answered B (entry 687) and Q-HPCOLD3-2 answered A (entry 688)
    changed_via: adr-kit
```

## Context

SAT (Smart Autotune Thermostat) has two stops that clear heating. The tolerance band stops heating when the room is at or above target + 0.1 degree. The cold
cutoff stops it when the requested setpoint is at or below the cold setpoint (28.2 for radiators, 22.0 for underfloor; `SATcontrol.ino:141-142`, `:458-459`).
For a heat pump the band stop waits for 600 s of burn, because a compressor must run at least 10 minutes (Sergeant D, register entry 650; Robert, release 2.0.0,
entry 654; ADR-343, Accepted 2026-12-17, code in commit 569cf1a7c). The cold cutoff has no such wait: it acts at once for every heat source. ADR-343 does not change it: its text says the cold cutoff of a heat pump is a separate decision (entries 667 and 669), and this ADR is that decision. This ADR does not change the band stop.

Question Q-HPCOLD1 put to Sergeant D asked whether the cold cutoff of a heat pump should also wait for 600 s. He answered with option B (a wait of 600 s for a
heat pump only; every other source keeps acting at once) and named release 2.0.0 (register entry 667, Discord, 2026-12-12). Register entries are private and are
cited here by number; this ADR does not quote them.

Refresh at origin/dev 7b49de03e (2026-12-17, opened in this session, `src/OTGW-firmware/SATcontrol.ino` and `SATchEnable.h`): the cold cutoff latch call is at `SATcontrol.ino:9026`; `satGetMinOnTimeSec()` `:511-514`; `satMinBurnMs()` `:1448-1452`; `satPwmColdCutWaitsForMinBurn()` `:1459`; `satBandWaitsForMinBurn()` `:1472` (its stop-edge guard `if (_sat_tolBandOff) return false;` is at `:1474`); the two call sites of `satChEnableDecide()` are `:9177` (diagnostic `d.chAsked`) and `:9203` (the sent CH); `satColdCutoff()` `SATchEnable.h:61`, `satColdCutoffLatched()` `:71`, `satChEnableDecide()` `:93` with the cutoff test at `:96`. In `tests/test_sat_cold_cut_min_burn.py` (opened by name only): `test_cutoff_of_a_lit_phase_acts_at_once` `:204`, the heat pump band cases `:269` to `:302`, the band pause cases `:314` to `:356`, the mutants `:367` to `:410`, the source tests `:429` to `:442`. Every other line number below is as of origin/dev 4b722b3ba and has moved by 14 to about 150 lines since the band code (ADR-343) landed; the code task re-traces them by symbol before it edits.

**Current lines and the line base (read in this session at origin/dev 485876df9, 2026-12-19).** The Musts and the Verification below cite symbols. Line numbers elsewhere in this ADR are at the commit the paragraph names: 4b722b3ba for "What the code looked like at the start" and for Decision, Trade-offs and Risks, 7b49de03e for the Refresh paragraph above; they have drifted and are not to be relied on. The lines of the symbols the Musts name today (`SATcontrol.ino` unless stated): `_sat_coldCut` `:471`; `satColdCutActive()` `:484-486`; `satGetMinOnTimeSec()` `:511-514`; `_sat_lastControlCS` `:1256`; `satMinBurnMs()` `:1472-1476`; `satPwmColdCutWaitsForMinBurn()` `:1483`; `satBandWaitsForMinBurn()` `:1496` (its stop-edge guard `:1498`, continuous clock `:1501`); `satApplyContinuous()` `:2619`; the continuous start rule `startRule` `:2678` and the 60 s flow follow after a CH flame-on `:2692-2696`; the cold cutoff latch call `:9303`; `satChEnableDecide()` calls `:9460` (diagnostic `d.chAsked`) and `:9486` (sent CH); the cycle tracker flame-on edge `SATcycles.ino:1074`; the band mutant `test_mutant_stop_edge_guard_dropped` `tests/test_sat_cold_cut_min_burn.py:410`.

What the code looked like at the start (opened in an earlier session, worktree wt-architect, origin/dev 4b722b3ba):

- The cutoff is a latch: `_sat_coldCut = satColdCutoffLatched(pidOutput, satGetColdSetpoint(), _sat_coldCut, satGetColdHysteresis())` once per tick
  (`SATcontrol.ino:8879`; the latch function is `SATchEnable.h:71-74`, the reader `satColdCutActive()` at `SATcontrol.ino:484-487`). A hysteresis keeps it from
  flipping every tick (entry 199, `SATchEnable.h:66-70`).
- The latch has four effects, all at once. (1) The control setpoint becomes `SAT_MIN_SETPOINT`, (2) PWM is paused with `satPwmPauseOnHeaterOff()`, (3) the
  modulation suppression is cleared (`SATcontrol.ino:9004-9019`), and (4) the CH (central heating enable) bit goes to 0 because `satChEnableDecide()` returns 0
  as soon as `satColdCutoff()` holds (`SATchEnable.h:93-99`, the line is `:96`), called at `SATcontrol.ino:9029` and `:9055`. `satChEnableDecide()` has no input
  for the heat source or for the burn time.
- While the latch is set, the PWM schedule does not run (`SATcontrol.ino:8952`: `eControlMode == SAT_MODE_PWM && !satColdCutActive()`), as in thermo-nova, where
  the heater-off branch skips `pwm.update` (comment `SATcontrol.ino:8946-8951`, `heating_control.py:202-234` at 7beaaf5). The schedule is the place where the
  PWM ignition anchor `_pwm_flameOnMs` is set (`SATcontrol.ino:1555-1556`).
- The reusable pieces: `satGetMinOnTimeSec()` returns 600 for `SAT_SRC_HEAT_PUMP` and 180 otherwise (`SATcontrol.ino:511-514`); `satMinBurnMs()` is the larger
  of that and `PWM_HEATER_STARTUP_MS` (`:1434-1438`); `satPwmColdCutWaitsForMinBurn()` (`:1445-1452`) and `satBandWaitsForMinBurn()` (`:1458-1464`) use it for the
  band stop. The cutoff calls none of them: the earlier cutoff wait was removed (comment at `:1441`, TASK-3151.4).
- Why the cutoff acts at once: ADR-305 (Accepted) decision 8, third bullet (`docs/adr/ADR-305-...md:175`: the cold cutoff acts at once; there is no 180 s wait
  before it ends an ON phase). It follows Robert's cleanup of 2026-11-28, register entry 519 (maintainer decision, Sergeant D not asked), which overturned the
  earlier cutoff delay of entries 31, 80, 260 and 275. Entry 667 records that entries 281 and 283 (a lit burner keeps 180 s through a cutoff) are overturned
  with it, in the register's reading.
- Three Accepted ADRs state the cutoff as a full heating-off. ADR-199 decision point 2 lists the CH rule of `satChEnableDecide`: "requested setpoint at or below the cold setpoint gives CH=0" (`ADR-199-...md:132`). ADR-250 added the band as one more input to `satChEnableDecide()` and names ADR-199 as amended (`ADR-250-...md:95`, `:166`); that is the precedent for what Decision point 2 does here. ADR-323 defines the full heating-off as, among others, the cold cutoff and says it pauses PWM (`ADR-323-...md:68`, `:100`); ADR-347 reads "full heating-off" in ADR-323 as four paths including the cold cutoff (`ADR-347-...md:110`).
- The host test `tests/test_sat_cold_cut_min_burn.py` pins this: its header (`:1-8`) names ADR-305 decision 8 and entry 519, `test_cutoff_of_a_lit_phase_acts_at_once`
  (`:204-214`) expects the cutoff on the first tick after the request drops, `test_mutant_cutoff_waits_for_the_min_burn_again` (`:367`) fails on a cutoff wait, and
  `test_the_cutoff_latch_does_not_read_the_helper` (`:429`) and `test_only_the_band_helper_calls_the_pwm_helper` (`:442`) pin who may call the helpers (their
  bodies were not opened in this session). The heat pump rules of the band stop start at `:269`.
- Alex Wijn's SAT 5.1.0 switches off at once at the cold setpoint for every source and has no heat pump minimum burn for it (entry 667, comparison section, which
  cites `heating_control.py:90, :310` at 9c2fad9; opened 2026-12-17: `:86-89` returns `HeaterState.ON` only when `requested_setpoint > COLD_SETPOINT`, and `:310` sends `HeaterState.ON if self._control_setpoint > COLD_SETPOINT else HeaterState.OFF`; neither line reads a heat source or a burn time). The 600 s heat pump rule is already ours (entries 197, 479, 650), so
  this is one more point where our SAT differs from the reference, as ADR-292 allows for a recorded decision.

## Decision

For a heat pump the cold cutoff takes effect only after the running CH burn has lasted 600 s and for a hybrid after 180 s (Sergeant D, entries 667 and 684, the same figures as the band wait, `satGetMinOnTimeSec()`, `SATcontrol.ino:511-514`); for the other heat sources (gas boiler, and AUTO (the setting that lets SAT choose the heat source), which maps to the gas boiler in this code) it keeps acting at once. This amends ADR-305 decision 8, third bullet, for the heat pump and the hybrid only; the rest of
decision 8 stands. It also amends ADR-199 decision point 2 for the heat pump and the hybrid only: during the wait the CH bit stays 1 although the requested setpoint is at or below the cold
setpoint, and `satChEnableDecide()` gets one more input for it, as it got one for the band in ADR-250 (`ADR-250-...md:95`, which names ADR-199 as amended, `:166`).

Line base: the line numbers in Decision points 1 to 3, in the first paragraph of point 4 and in Trade-offs are at 4b722b3ba and have drifted; the four paragraphs added to point 4 (applied flag, arming versus hold, per-flame clock, early returns) use origin/dev df95b39f4 lines (`src/` unchanged at d7669bbbd); the Musts and the Verification below use current lines (origin/dev df95b39f4, 2026-12-19) or symbols, and the code task re-reads them.

Behaviour: Sergeant D, register entry 667 (option B). Release 2.0.0: Sergeant D (entry 667) and Robert (entry 669, interactive 21:07). The four points below are proposals of the
architect, to be confirmed by the code task:

1. **Four effects are held, the other readers of the latch are not (in PWM the previous CS is sent: Sergeant D, entry 682, option A; in continuous mode today's computation: entry 687, option B).** While the wait holds, these four effects of the cutoff do not take effect: the control setpoint (CS) is
   not forced to `SAT_MIN_SETPOINT`, PWM is not paused (`satPwmPauseOnHeaterOff()`), the explicit clear of the modulation suppression (`SATcontrol.ino:9450`) is skipped, and the CH
   bit stays 1. When the wait ends and the latch is still set, all four take effect on that tick, as today. If the request rises above the cold setpoint plus hysteresis during
   the wait, the latch clears and the cutoff never takes effect. The latch itself stays set during the wait, so every other reader of it still acts at once; they are listed
   under Trade-offs. In particular the modulation suppression is already off during the wait (the Must below), so holding its explicit clear changes nothing in practice.
2. **Where it is applied (proposal).** At the place where the latch is used, not in the latch: the local `coldCutoff` at `SATcontrol.ino:9004` becomes "the cutoff has taken
   effect" (false while the wait holds), and `satChEnableDecide()` gets one more input, "cold cutoff held", so that `satColdCutoff()` (`SATchEnable.h:96`) is skipped while it is
   true; this is the amendment of ADR-199 point 2. Both call sites of `satChEnableDecide()` must pass it: the diagnostic `d.chAsked` at `:9029`, which has its own `!coldCutoff &&`
   before the call, and the sent CH at `:9055`, which has not; if only one gets the input, the diagnostic and the sent CH disagree. The narration at `:9005-9008` reads the same local
   `coldCutoff`, so with this choice it fires when the cutoff takes effect and not at the latch edge. The latch and `satColdThreshold()` stay as they are, because many readers
   rely on them (`SATcontrol.ino:1712, :1726, :1774, :1923, :2626, :2665, :8629, :8940, :8960`); the PWM schedule keeps being skipped while the latch is set, as in thermo-nova.
   Reading of ADR-323 and ADR-347 during the wait: their "full heating-off" for the cold cutoff of a heat pump starts when the wait ends. During the wait CH is 1 and PWM is neither
   paused nor advanced (the schedule is skipped); when the wait ends ADR-323 applies unchanged (PWM paused, CH 0, minimum CS). Their text is not edited, as ADR-347 did for
   ADR-323 (`ADR-347-...md:110`).
3. **A bounded clock (decided by Sergeant D, entry 683, option A: from the moment this flame lit, PWM and continuous alike; found in this review and confirmed by two second readers).** The wait counts the burn of the lit flame from the cycle tracker's flame-on edge
   (`satCycleGetFlameOnStartMs()`, set at `SATcycles.ino:1074`; the edge is processed in the control loop at `SATcontrol.ino:8538-8542`), in PWM and in continuous mode alike, and
   ends at `satMinBurnMs()` of burn. It must not use `satPwmColdCutWaitsForMinBurn()` as it is: that helper returns true while the PWM ignition anchor `_pwm_flameOnMs` is 0
   ("the schedule sets it on this tick", `SATcontrol.ino:1449`), and the schedule does not run while the cutoff latch is set (`:8952`). If the request fell below cold after
   ignition but before the schedule saw the flame, the anchor stays 0 and the wait never ends: a heat pump would burn until the request rose again. The band stop does not have
   this problem because the band does not skip the schedule. Differences from what exists, stated so that "same figure" is not read as "same clock": (a) the band wait
   `satBandWaitsForMinBurn()` uses the PWM helper in PWM mode (`SATcontrol.ino:1461`) and the flame-on edge in continuous mode (`:1463`), and our reading of entry 667 (its
   interpretation 2) was the same split; this ADR uses the cycle tracker's edge in both modes because it does not depend on the skipped schedule. It is not the only clock that
   does not: `_sat_chFlameOnMs` (`SATcontrol.ino:969-971`, set at `:8545-8549`) is a second one. It is the edge of a CH flame only, 0 for a flame lit by a hot-water draw and for a
   flame that was already burning when SAT was enabled (`_sat_flameOffSeen`, `:973-975`), and it is cleared when the flame goes dark. It is not taken because the minimum burn is the
   age of the real flame, across PWM and continuous flips (entry 479, Sergeant D, 2.0.0), so a flame that began as a hot-water draw and went on as CH has already burned, and a clock that is 0
   for such a flame would need a second rule for "no clock". Open to the code task if a trace shows a simpler equal path. (b) The cycle tracker's edge is set on every flame-on edge whichever
   demand lit it, so a flame lit by a hot-water draw that then goes on as CH keeps its older edge and the wait is shorter than 600 s of CH burn in that case; entry 479 reads the burn
   the same way. The band wait already uses this edge in continuous mode, so this is not new, but it is new for PWM mode.
4. **Conditions (proposal, same as the band's helper, plus the stop edge).** The wait is entered only at the stop edge: when the latch has just set, and in PWM mode only while
   the PWM ON phase runs (`bPwmFlameRequested`, the first test of the existing helper at `SATcontrol.ino:1447`). It holds while the CH flame is lit, hot water is not active and
   the burn is younger than `satMinBurnMs()`. Once the cutoff has taken effect (the wait ended, or none was owed), a state flag of its own records it, and the wait is not entered
   again until the latch clears. The flag is needed because the latch cannot tell held from applied: without it a hot-water draw that lights the flame while the cutoff is applied
   would re-hold it and put CH back to 1 at a cold request. The band has the same guard at `:1498` and a mutant for it at `tests/test_sat_cold_cut_min_burn.py:410`, as entry 659 does
   for the band. Why the PWM condition cannot be dropped: with the latch set `satPwmDrivesSetpoint` is false (`:1712`), so once the held input skips `SATchEnable.h:96`,
   `satChEnableDecide()` falls past the OFF-phase rule (`:98`) and returns 1, and `satApplyPWM` returns the previous CS (`:1726-1727`), which is the request when the last CS was 10
   (`:1721`; the OFF (heating off)-phase CS is at `:1731`). A PWM OFF phase, CH 0 and CS 10 today, would get CH 1 and CS = request for up to 600 s. It is reachable when the flame goes out and
   relights inside an ON phase (the cycle tracker's edge moves to the relight, the PWM anchor keeps the original), the ON phase ends with the flame lit, and the request then drops
   below cold. So the hold never raises CH from 0 to 1. A dark flame or a hot-water draw ends the wait at once, so the cutoff acts at once, in both modes: the band wait has the same two early exits in the PWM helper (`satPwmColdCutWaitsForMinBurn()`) and in the continuous branch (`satBandWaitsForMinBurn()`), both with `if (!satIsFlameOn() || state.sat.bDhwActive) return false;`; only the clock differs (the PWM helper returns true on a zero anchor). This part is decided as our advice under the 24 hour rule (Q-HPCOLD2-4, SD-AUTO-20261219-01, register entry 686, not Sergeant D's answer, open to his correction); a boiler fault and SAT off are not part of the question and keep acting as today
   (entry 667 lists the dark flame and hot-water case as not stated by Sergeant D; entry 686 is our advice for it). The stop-edge rule and the PWM condition are not advice: they follow from how the
   latch and the CH decision work.
   **The applied flag, defined once.** True: no wait may arm (the cutoff has taken effect, or none is owed: boot, start, resume, hot water). False: the next latch edge may arm a wait. The Musts set and clear it as listed there.
   **Arming conditions versus the hold (fresh reader 2026-12-19, our reading of the design, not a change).** The arming conditions (latch just set, flag clear, last CH sent 1, PWM ON phase in PWM mode, source heat pump or hybrid) are read once, at the stop edge. Every tick of the hold re-reads only the latch (it clears if the request rises above cold plus hysteresis), the flame, hot water and the burn age. In PWM the tolerance band has its own wait (`satPwmColdCutWaitsForMinBurn()`, anchored at the PWM ignition) and the cold hold counts from the cycle tracker's edge, so the two can end on different ticks: a band stop that takes effect during the cold hold sends CH 0 by its own rule, and the cold hold then keeps only CS and PWM until its clock ends; a host test pins it. The PWM ON-phase condition is believed to guard the tick in which the ON phase ends and the request drops in the same tick (the last CH sent is still 1 from the ON tick, the phase is already OFF); Robert decided (register entry 691, interactive, 2026-12-19, before 15:01): the code task may leave the condition out when no host test goes red without it (YAGNI).
   **The 600 s are bounded per flame, not per wait.** If the flame goes out and relights between two ticks, the cycle tracker's edge restarts (`SATcycles.ino:1074`) and the hold counts again from the relight; a dark flame seen on a tick ends the hold at once. A relight is a new compressor start, so a new minimum is right.
   **Early returns before the latch.** Hot water, the fault stop, the valves-closed path and the summer simmer are covered above. The thermal safe-fallback (`SATcontrol.ino:9143-9161`) sends CH 1 and returns before the latch, and does not touch the flag; this is our reading (architect), not a decision: entries 683, 686 and 688 do not cover it. It is a control state, a request that drops after it is a drop SAT sees while burning, and an old flame clock (hours) gives no wait because the hold runs only while the burn is younger than `satMinBurnMs()`; a recently lit flame does give one, as it should for a compressor. Side effect: thermal-safe sets `_sat_lastControlCS` to the safe setpoint (`SATcontrol.ino:9150`), so a PWM hold armed right after it sends that safe CS as the previous CS (`:1760`, returned at `:1768-1769`) until the hold ends; the code task pins it with a case.
Not changed: the band stop and its 600 s for a heat pump (ADR-343), the 600 s PWM minimum off time, the ignition wait, and every other stop path (fault, hot water,
SAT off, safety, valves, summer).

## Decision Contract

### Must

- Keep the cold cutoff acting at once for a gas boiler and the AUTO source.
- For a heat pump and a hybrid, hold the four effects of the cutoff (control setpoint, PWM pause, the explicit suppression clear, CH bit) until the flame has burned `satMinBurnMs()` (600 s, hybrid 180 s) since the cycle tracker's flame-on edge, whatever demand lit it; then take them on that tick if the latch is still set. During the hold in PWM mode the previous CS is sent (entry 682, read as holding for a hybrid too); in continuous mode the CS is what `satApplyContinuous()` and the continuous setpoint compute today, with no new rule (Sergeant D, entry 687, option B); the heat pump may stop burning by itself before the wait is over, which he accepted and which is not measured.
- Leave `satColdCutoffLatched()` and `satColdThreshold()` unchanged. Consequence, to be pinned by a test: during the wait the modulation suppression is off and the PWM CS is frozen at the previous CS, because with the latch set `satApplyPWM` clears `bModSuppressed` at `SATcontrol.ino:1758` and returns the previous CS at `:1768-1769`, the 3 s refresh stops at `:1818` (PWM) and `:2722` (continuous), and continuous mode clears it at `:9420`. Exception: with no valid flow temperature PWM computes the continuous result (`:1762-1766`), so there the CS during the wait is the continuous one, not the previous CS; entry 682 asked about the previous CS and entry 687 accepts the continuous computation, so no new rule is made for this corner.
- Bound the wait by a clock that does not depend on the PWM schedule (the flame-on edge of the cycle tracker).
- End the wait at once when the flame is dark or hot water is active (advice, SD-AUTO-20261219-01, entry 686). The hot-water tick returns before the latch is read (`SATcontrol.ino:9036-9065`), so the wait cannot end inside the cutoff code: the hot-water branch sets the applied flag on every draw tick, whatever the latch says (the latch is frozen during the draw, and a request that dropped inside it is first seen on the tick after it; a draw tick with a clear latch costs nothing, because the first tick after the draw clears the flag again when the latch is clear), and the first tick after the draw takes the cutoff at once if the latch is set. A dark flame does the same in the cutoff code, in the tick where the cutoff takes effect.
- Enter the wait only at the stop edge, with a state flag of its own (not named `_sat_coldCutDeferred`, which the structure test forbids) that marks an applied cutoff until the latch clears, so that a flame lit while the cutoff is applied never re-holds it. Order of the flag, because `_sat_coldCut` has one writer (`SATcontrol.ino:9303`), starts false (`:471`), is not reset by `satDisable` (`:4430-4505`) and stays frozen across every early return before `:9303` (OpenTherm link and restart gates `:8897-8942`, hot water `:9036-9065`, fault stop `:9122-9135`, thermal-safe `:9143-9161`, summer simmer `:9177-9191`): the applied flag (defined once in Decision point 4) is set at every boot, every SAT start and every resume after a hand-back (on the `state.sat.bActive` false-to-true edge in `satControlLoopRun()`, just before `state.sat.bActive = true;` at `:9013`: `bActive` starts false (`SATtypes.h:183`) and every `satDisable()` clears it (`:4467`), and the two hand-backs that keep PWM (outside temperature `:4690`, flow `:4735`) leave the mode PWM, so the `SAT_MODE_OFF` branch at `:9014` does not run on their resume; the edge is the one place for boot, enable and every resume in any mode), in the hot-water branch, and in the tick where the cutoff takes effect; it is cleared only in a tick that reaches `:9303` with the latch clear. The wait is armed only when the latch is set, the flag is clear and the conditions below hold. So a cold request on the first tick after a start, a resume or a boot acts at once, whatever the flame clock says (entry 688, option A), and a stale latch value cannot arm a wait.
- In PWM mode enter the wait only while the PWM ON phase runs (`bPwmFlameRequested`), and in both modes only when the last CH sent was 1 (`state.sat.iLastSentCH`, read at `SATcontrol.ino:9325`): the fault stop (both modes, `:9122-9135`), the valves-closed path (`:9193-9207`) and the summer simmer (`:9177-9191`) send CH 0 and return before the latch, and a cold request after them must not be answered with CH 1. The hold never raises CH from 0 to 1.
- Wait only when `satGetEffectiveHeatingSource()` (`SATcontrol.ino:316-320`) is `SAT_SRC_HEAT_PUMP` or `SAT_SRC_HYBRID`; the length is `satMinBurnMs()`, which returns 180 s for a gas boiler too, so the length alone cannot decide whether to wait.
- Pass the held input to both calls of `satChEnableDecide()`: the diagnostic `d.chAsked` and the sent CH (current lines in the table under Context).
- Start state of the applied flag (Sergeant D, entry 688, option A, read as the order in the flag Must above): after a boot the latch is never already set (`:471`), so "already latched" is read as "applied at the start": a request at or below the cold setpoint on the first tick after a boot, an enable or an ADR-333 resume acts at once, with no wait. The wait guards only a drop of the request that SAT sees while in control (the flag cleared by an earlier tick with a clear latch). A restart can therefore cut a heat pump that has burned less than 600 s; he accepted that. A flame that lit while SAT was off is first seen on the first tick SAT runs again (`_sat_prevFlameState` is stale, `:968`; the clock is set at `SATcycles.ino:1074`), so a wait armed afterwards counts from that tick and can be longer than the real remaining burn; this is the clock of the band wait too and is accepted. A host test pins each case. A source change during the wait re-evaluates `satMinBurnMs()` on the next tick (it reads the source on every call): a hybrid that is switched to a heat pump waits for 600 s of burn from the same flame-on edge, a heat pump switched to a gas boiler: the hold reads the source only at the stop edge and then only the length `satMinBurnMs()`, which returns 180 s for a gas boiler too, so the hold ends once 180 s of burn have passed (at once when the flame is older); our reading of the design, chosen over a re-read of the source gate on every tick because it needs no extra input; a host test pins both.

### Must Not

- Wait for a gas boiler or the AUTO source; give the heat pump 180 s instead of 600 s (Q-HPCOLD1 option C, not chosen).
- Change the band stop, the 600 s minimum CH-off after a band stop, the ignition wait or any other stop path.
- Let the wait run longer than `satMinBurnMs()` after the flame-on edge.

### Exceptions

- None.

### Verification

- `tests/test_sat_cold_cut_min_burn.py` is changed with the code, in the same style as the band cases (real cold-cut state and real control-tick segment compiled
  on the host; `:12-24`). Cases: for a heat pump, PWM and continuous, a request below cold with a lit flame younger than 600 s keeps CH 1 and the CS unchanged until
  the flame-on edge + 600 s, then CH 0, CS 10, PWM paused; a request that rises above cold + hysteresis during the wait never cuts; a dark flame, an unlit phase and
  a hot-water draw cut at once (advice, entry 686); the latch arrives before the PWM anchor is set and the cutoff still takes effect at flame-on + 600 s (red on the helper without
  the bounded clock); gas boiler and AUTO keep `test_cutoff_of_a_lit_phase_acts_at_once` (parametrised by source); a hybrid keeps CH 1 and the CS for 180 s of burn and then cuts, in PWM and continuous.
- Continuous mode (entry 687, option B): the CS sent during the hold equals today's continuous computation, pinned against `satApplyContinuous()` and the 60 s flow follow with a flow above the request and a CH flame-on 30 s and 300 s back (`fModSupOffset`, default 1.0, `SATtypes.h:575`); red on a mutant that forces the previous CS in continuous mode.
- Start state (entry 688, option A): SAT enable or resume with a cold request on the first tick and a flame younger than `satMinBurnMs()` acts at once, also when the latch holds a stale set value from before the stop and also when the flame lit while SAT was off (stale `_sat_prevFlameState`); a boot with the flame lit and a cold request on the first tick after the 60 s boot silence (`SAT_BOOT_SILENCE_MS`, `SATcontrol.ino:4618`) acts at once; the wait arms only when the flag is clear (red on a mutant that arms it from the flame age or from the latch edge alone).
- Early exits and states (fresh reader 2026-12-19): the fault stop (both modes), the valves-closed path or the summer simmer ends, then a cold request with a lit flame: CH stays 0 (`iLastSentCH` guard; red without it); a hot-water draw during the wait needs a new case in which the request drops BEFORE the draw, so that the wait is armed when the draw starts and the first tick after it acts at once (red without the hot-water flag set); the existing `test_cutoff_during_a_draw_is_taken_on_the_first_tick_after_it` (`tests/test_sat_cold_cut_min_burn.py:231`) drops the request at 105 s INSIDE the draw (100 to 155 s); run for a heat pump it is already the red case of the hot-water flag: without the flag, the flag was cleared at tick 90 (latch clear), the last CH sent is 1, the PWM ON phase runs and the flame is 140 s old at tick 180, so a wait would arm at tick 180 instead of the cutoff acting at once (a gas boiler variant stays green, the source gate blocks it); a case with the drop BEFORE the draw (wait armed when the draw starts) is added besides it; PWM with no valid flow temperature during the wait: the CS is the continuous result, pinned as the exception; a gas boiler and AUTO never arm the wait whatever `satMinBurnMs()` returns (red on a mutant without the source gate). Source change during the wait: hybrid to heat pump keeps waiting to 600 s, heat pump to gas boiler ends the hold once 180 s of burn have passed. Each guard needs its own red case, found by the code task: the `iLastSentCH` guard blocks a re-arm after an applied cutoff on its own (CH sent 0), so the flag's red cases are the heat pump variant of `:231` above, a continuous enable or resume with last CH 1, and the drop-before-the-draw case; a relight inside an ON phase followed by a cold request goes red without the PWM ON-phase condition only when the ON phase ends in the same tick (see Decision point 4), otherwise the OFF phase sends CH 0 and the `iLastSentCH` guard already blocks it. The PWM ON-phase condition is left out when no test goes red without it (Robert, entry 691); for any other guard with no red case the code task asks before it drops it.
- Reach of the host harness (fresh reader 2026-12-19, corrected by the third reader): the existing harness compiles the real stretch of `satControlLoopRun()` from the solar offset (`:9279`) to `satSendCH` (`:9486`; `tests/test_sat_cold_cut_min_burn.py:113-127`), and its `build()` (`:129-157`) also compiles the real PWM block, the cold-cut state, the cycle extract, the source mapper and `satGetMinOnTimeSec()`. Inside the stretch are the latch (`:9303`), the clearing of the applied flag and the setting of it in the tick where the cutoff takes effect. Outside it are the two other flag setters: the `bActive` false-to-true edge (`:9013`) and the hot-water branch (`:9036-9065`, re-modelled in the driver at `:94-99`); the fault, valves, summer and safety paths are not cut in either (`:20-21`). Cases for the outside setters in the old harness would be driver re-implementations, which prove nothing about the firmware (project rule). The code task widens the compiled cut to start at the `bActive` edge (about `:9011`), with the hot-water branch and the other early returns inside it and their inputs stubbed, and says in its notes which cases it could not reach; those become bench cases (otgw-bench-tester), recorded as not proven on the host.
- More cases: a PWM OFF phase whose flame went out and relit inside the previous ON phase, then a request below cold: CH stays 0 and CS stays 10 (red without the PWM condition); a
  hot-water draw that lights the flame while the cutoff is applied: the cutoff is not re-held and CH stays 0 (red only if the `iLastSentCH` guard is also removed; the flag's own red cases are listed above; same shape as the band mutant `test_mutant_stop_edge_guard_dropped` in the same test file).
- Mutants: the wait for every source (gas boiler included); the hybrid given 600 s or no wait; the wait dropped for a heat pump; the PWM anchor used instead of the flame-on edge (never ends); the CH bit held but the CS
  forced to 10; the band stop changed; the stop-edge flag dropped; the PWM ON-phase condition dropped.
- Structure tests (`tests/test_sat_cold_cut_min_burn.py`): under this design only `test_the_band_wait_and_the_on_phase_hold_share_one_figure` (`:435-440`) can break, and only if the new reader writes the
  text `< satMinBurnMs();`, because it asserts that text occurs exactly twice (`:438`); it then goes through the helper or the assertion changes. `test_the_cutoff_latch_does_not_read_the_helper`
  (`:429-433`) and `test_only_the_band_helper_calls_the_pwm_helper` (`:442-448`) keep passing and guard Musts of this ADR, so they stay as they are. Warning for the code task: `:430` forbids the name
  `_sat_coldCutDeferred` in the source, so the state flag of Decision point 4 needs another name.
- Bench (otgw-bench-tester, through the coordinator, outline): with the source set to heat pump and a lit flame from the bench simulator
  (`docs/sat/bench-simulator-1412-20.md`), drop the request below the cold setpoint and read the narration and the sent CS and CH: they must stay until 600 s after
  the flame-on edge; repeat with a hybrid source (180 s) and with a gas boiler source (cutoff at once). Not run here: a bench run and a real heat pump.

## Alternatives Considered

### Alternative A: leave ADR-305 decision 8 as it is

Rejected by the behaviour owner: Sergeant D answered B (entry 667). Cost of keeping it: a compressor can stop after less than 10 minutes when the request falls
below the cold setpoint, while the band stop of the same compressor waits.

### Alternative B: 180 s for every source (Q-HPCOLD1 option C)

Not chosen by Sergeant D. It would restore the cutoff delay that entry 519 removed for gas boilers and would still stop a heat pump after 3 minutes.

### Alternative C: make `satColdCutActive()` itself hold-aware

One function change, and every reader follows. Rejected as the first choice: the PWM schedule would then run during the wait with a request below cold, which thermo-nova
does not do for the heater-off branch (`SATcontrol.ino:8946-8951`), and the bounded clock would not be needed for the anchor. The effect-site choice (Decision point 2) keeps ADR-305's PWM
behaviour and changes only what the latch does to the boiler. Open to the developer if a trace shows a simpler equal path.

### Alternative E: a hybrid cuts at once like a gas boiler

Our recommendation (the 600 s protect a compressor, a hybrid has a gas boiler that restarts freely, entry 667 names the heat pump only). Sergeant D chose B instead (entry 684): a hybrid waits 180 s of burn at the cold setpoint, as it does in the band. It is his decision and stands.

### Alternative D: use the existing helper unchanged

Rejected: it can hold forever (Decision point 3).

## Consequences

**Benefits**

- A heat pump compressor runs at least 10 minutes whichever stop asks, the band or the cold cutoff (entries 197, 479, 650, 667).
- Gas boiler and AUTO behaviour does not change; a hybrid gains a 180 s wait, the figure it already has in the band.
- The wait reuses the burn figure of ADR-343 (`satMinBurnMs()`), so the three heat pump figures cannot drift apart (the clock differs, Decision point 3).

**Trade-offs**

- Field behaviour for heat pumps (and, up to 3 minutes, for a hybrid): heating can stay on up to 10 minutes after the request fell to or below the cold setpoint. The room and the flow temperature may
  rise above what the cutoff alone would allow, by an amount that is not measured; the time is bounded at 600 s of burn. No heat pump field capture was read for this ADR.
- The latch is a flag that is set at once, so during the wait these readers still act as if the cutoff had taken effect, while CH is still 1 (all at origin/dev 4b722b3ba):
  the PWM schedule is skipped (`SATcontrol.ino:8952`, `:8629`); the overshoot switch check is skipped (`:8940-8943`); the PWM exit timers are reset (`:8960-8963`);
  `satPwmDrivesSetpoint` is false (`:1712`); the no-return flood guard is blocked (`:1923`); the continuous start rule is off (`:2626`); the 5 s clamp refresh is off (`:2665`);
  and the modulation suppression is off and the PWM CS is held at the previous CS (`:1720`, `:1726-1727`, `:1774`, `:8989`). The edge narration "Heating off: ..." (`:9005-9008`) reads the
  local `coldCutoff` of `:9004`, so with the choice of Decision point 2 it fires when the cutoff takes effect, not at the latch edge; a "held" line at the latch edge is optional and left to the code task.
- The latch flag read by the web API or by MQTT (the message broker protocol) can say "cold cutoff" while CH is still on during the wait. Whether to publish a "held" flag is left to the code task
  (nothing in this ADR needs it).
- A third reader of the minimum burn exists next to the band and the PWM ON phase hold.

**Risks and mitigations**

- *Risk*: an unbounded wait through the missing anchor. *Mitigation*: Decision point 3, with a red test.
- *Risk*: what CS goes out in continuous mode during the hold. The call site is `satContinuousSetpoint()` (`SATcontrol.ino:8977`). With the request at or below the cold setpoint `startRule`
  is false (`:2626`). Within 60 s of a CH flame-on the CS follows the flow (`:2639-2644`); otherwise `satApplyContinuous()` decides: flame off or flow invalid gives the request (`:2583-2592`), a flow at or below the
  request gives the request (`:2595-2596`), else `max(request, min(flow - fFlowOffset, previous CS))` (`:2605-2609`). So the CS is the request, the flow follow, or a ratchet that only goes down; it is never the
  minimum setpoint. *Decided*: Sergeant D, entry 687 (B): today's computation stands, so the CS may be as low as the request while CH stays 1, and a heat pump may stop burning before the wait is over; accepted, not measured. *Mitigation*: a continuous-mode host test pins the CS during the wait to today's computation.
- *Risk*: the flap assumption of ADR-322 (Accepted): its Risks section says the cold cutoff acts at once without the 180 s minimum burn, so CH can toggle every control tick while the request hovers around the
  cold setpoint (`ADR-322-...md:117`), and its gate is the simulation `tests/sim_sat_cold_hysteresis_day.cpp`. For a heat pump the hold changes that assumption: a cut can follow a burn only after 600 s of burn
  (a short burn is not cut), so the toggle rate of a heat pump on underfloor (cold setpoint 22.0) is bounded by the burn, the hysteresis of the latch is unchanged. I did not read or run the simulation and do
  not know whether it models the source; the code task checks that before the beta. *Mitigation*: the same hysteresis test and the host cases above.
- *Risk*: a late change to the control path of 2.0.0. *Mitigation*: the same function and release as ADR-343's code task; host test old-versus-fix and the bench outline
  above before the beta.
- *Risk*: a flame lit by hot water and continued as CH shortens the wait (Decision point 3, b). *Mitigation*: stated; how often a heat pump runs that sequence is not measured.

## Open Questions

- [x] Robert: do you agree that this narrows your entry 519 and ADR-305 decision 8 for the heat pump only (the cold cutoff of a heat pump waits 600 s of burn, every other source acts at once, as Sergeant D answered)? Recommendation: yes. -- **Answered 2026-12-12 by Robert (interactive, 21:07):** he chose the recommended option "yes, in 2.0.0", recorded as register entry 669: the rule of entry 667 ships and narrows his entry 519 and ADR-305 decision 8 for the heat pump only. This is not an acceptance of this ADR.
- [x] Robert: does this change ship in 2.0.0 (as Sergeant D named) or 2.1.0? Recommendation: 2.0.0. -- **Answered 2026-12-12 by Robert (interactive, 21:07):** 2.0.0, in the same answer, entry 669.
- [x] Q-HPCOLD2-1 (Sergeant D, what we send during the wait): A, keep the previous control setpoint, CH stays 1. -- **Answered 2026-12-18 by Sergeant D** (register entry 682, a bare letter, option A as posted, in time).
- [x] Q-HPCOLD2-2 (Sergeant D, how the 600 s are counted): A, from the moment this flame lit (the flame-on edge of the cycle tracker), PWM and continuous alike. The band stop clock as it is was not offered (it can hold without end in PWM, Decision point 3). -- **Answered 2026-12-18 by Sergeant D** (register entry 683).
- [x] Q-HPCOLD2-3 (Sergeant D, hybrid): B, a hybrid waits too, 180 s of burn from the moment the flame lit; a gas boiler cuts at once. Against our recommendation A. -- **Answered 2026-12-18 by Sergeant D** (register entry 684); AUTO was not named and keeps acting at once (our reading).
- [x] Q-HPCOLD2-4 (Sergeant D, what ends the wait early; posted 2026-12-18 10:08 UTC): A) a hot-water draw and a flame that is not lit end the wait at once, as the band wait does in both modes (the same early exit in `satPwmColdCutWaitsForMinBurn()` and `satBandWaitsForMinBurn()`) (our recommendation); B) the wait also holds through a hot-water draw. A boiler fault and SAT off are not part of the question and keep their own rules. -- **Decided without his answer on 2026-12-19** (24 hour rule, register entry 686, SD-AUTO-20261219-01): option A, our advice, not his decision; told to him in #dev-sat-mqtt; he can correct it and his answer then beats it.
- [x] Q-HPCOLD3-1 (Sergeant D, SAT behaviour): in continuous mode, what CS goes out during the wait? -- **Answered 2026-12-19 by Sergeant D** (register entry 687, a bare letter, "B", message 1583834690383515651, in time): B, what continuous mode computes today; our recommendation was A. Original options:  A) the previous CS, the last CS SAT computed (`_sat_lastControlCS`, `SATcontrol.ino:9408` at origin/dev 2fe861e3f), as in PWM (our recommendation); B) what continuous mode computes today (the higher of the request and flow minus 1.0 within 60 s of a CH flame start that SAT saw, else the request or the held clamp), so the CS falls to the request itself, as low as 10, while CH stays 1; nothing holds it at the cold setpoint. Checked by a second reader 2026-12-19. Asked in #dev-sat-mqtt on 2026-12-19; the 24 hour rule applies.
- [x] Q-HPCOLD3-2 (Sergeant D, SAT behaviour): **Answered 2026-12-19 by Sergeant D** (register entry 688, a bare letter, "A", message 1583836782204559472, in time, equal to our recommendation). start state when the age of the flame is unknown (SAT starts or resumes after an ADR-333 hand-back with the latch already set, or a reboot with a compressor running): A) a latch already set counts as an applied cutoff, it acts at once (our recommendation); B) the wait applies, counted from the moment SAT sees the flame. Facts (second reader, 2026-12-19): the latch is not reset by SAT off or a hand-back (`satDisable`, `SATcontrol.ino:4430-4475`); SAT ignores the flame for 60 s after a boot (`:8937`) and the flame clock starts at the first flame-on sample after that (`SATcycles.ino:1061-1074`), so a reboot adds at least 60 s to the up to 600 s of burn; and when SAT goes off with the flame burning and returns with the flame burning, no flame edge is seen in between, so the flame clock keeps its old value and the wait may already be over. To be asked after Q-HPCOLD3-1 is answered or after 24 hours.
- [x] Robert: may the code task drop the PWM ON-phase arming condition (Decision point 4) if it cannot make a host test red without it (YAGNI)? Recommendation: yes. -- **Answered 2026-12-19 by Robert (interactive, before 15:01, relayed):** "Ja, weglaten als geen test rood gaat (Aanbevolen)", register entry 691. It applies to this one condition only.
- Q-HPCOLD2-1 to -3 are answered by Sergeant D; Q-HPCOLD2-4 is decided under the 24 hour rule. The 24 hour rule (register entries 678 and 679, Robert 2026-12-17) says that a question that waits longer than 24 hours for his answer is decided by Robert or by our recommendation, recorded as its own entry `SD-AUTO-YYYYMMDD-NN`, and told to him; his later answer beats it and a later entry names the earlier one. The readings in this ADR are ours, none is in his words (entry 667 interpretation 2 and 4).

## Readings and Limits

Implementation notes of the architect. They are not Q-ids and are not asked of Sergeant D; they are asked later only if the code task finds them unclear.

- **What is held:** the four effects of the cutoff (CS not forced to the minimum, PWM not paused, the explicit suppression clear skipped, CH bit stays 1) are held together until the lit CH flame has burned `satMinBurnMs()`; then all four take effect on that tick if the latch is still set (Decision point 1). Q-HPCOLD2-1 decides only which CS goes out during the wait.
- **When the wait starts:** only at the stop edge, and in PWM only while the ON phase runs, so the hold never raises CH from 0 to 1 (Decision point 4; this follows from how the latch and the CH decision work).
- **Where in the code:** at the place where the latch is used, with one more input to `satChEnableDecide()` at both call sites (Decision point 2). Implementation, not asked.

- [ ] Robert: accept this ADR. ADR-343 is Accepted (2026-12-17), so this ADR reuses an accepted figure and helper. Needs his explicit yes for that one action, after a second reader (coordinator, Opus) has read the new text; the architect never sets Accepted. At accept the Status line names the host test if the heat pump cases exist.

## Related Decisions

- **ADR-305 (SAT mode switching follows thermo-nova)**: amended in decision 8, third bullet, and in its Must "End PWM on the tick the cold cutoff comes", for the heat pump and the hybrid only (during the wait PWM is not ended; it ends when the wait ends).
- **ADR-199 (SAT cold state and CH-enable rule)**: amended in decision point 2 (the CH rule of `satChEnableDecide`) for the heat pump and the hybrid only: during the wait CH stays 1.
- **ADR-250 and ADR-253 (tolerance band)**: unchanged; ADR-250 is the precedent for adding an input to `satChEnableDecide()` and naming ADR-199 as amended.
- **ADR-323 and ADR-347 (full heating-off pauses PWM)**: not edited; for a heat pump their cold cutoff starts when the wait ends (Decision point 2).
- **ADR-332 (SAT pre-flame floor and CS rules)**: its Must Not forbids lifting the cold cutoff CS 10. This ADR does not lift it: the cutoff CS 10 starts when the wait ends (Decision point 1); during the wait the CS is the one the Decision names, not a lifted cutoff CS.
- **ADR-333 (SAT hands control back to the thermostat when the flow temperature is missing)**: a hand-back and resume with the latch already set is the start state of Q-HPCOLD3-2: it acts at once (entry 688).
- **ADR-343 (heat pump band stop waits 600 s of burn)**: same figure and helper; ADR-343 leaves the cutoff alone, this ADR decides it. ADR-343 is Accepted (2026-12-17).
- **ADR-322 (cold setpoint hysteresis)**: its risk text assumes an at-once cutoff; for a heat pump the hold bounds the toggle rate (Risks).
- **ADR-292 (SAT ground truth order)**: a recorded decision wins over the code.

## References

- Alex Wijn's SAT, the reference implementation (not leading, ADR-292): https://github.com/Alexwijn/SAT
- Register entries (private, by number): 688 (Q-HPCOLD3-2 answered A), 687 (Q-HPCOLD3-1 answered B), 686 (Q-HPCOLD2-4 decided under the 24 hour rule), 667 (Q-HPCOLD1 answered B, 2.0.0), 669 (Robert: ships in 2.0.0, narrows 519), 519 (cleanup in one go, cold cutoff acts at once), 650 (band stop of a heat pump), 654 (release of the band stop), 659 (the minimum burn is read at the stop edge only), 188 and 197 (hybrid and heat pump minimum burn), 682 (the previous CS is sent), 683 (the clock), 684 (a hybrid waits 180 s).
- Source lines opened in this session (origin/dev 4b722b3ba): `SATcontrol.ino:141-142, 458-459, 484-487, 511-514, 969-975, 1434-1464, 1555-1556, 1712-1731, 1774, 1923, 2583-2609, 2626, 2639-2644, 2665, 8538-8549, 8629, 8879, 8940-8963, 8977, 8989, 9004-9019, 9029, 9055`; `SATcycles.ino:1055-1075`; `SATchEnable.h:61-99`; `tests/test_sat_cold_cut_min_burn.py:1-24, 204-214, 269, 367, 420, 429-448`; ADR-305 decision 8 (`:172-178`); ADR-343 Status, Decision and Open Questions; ADR-199 point 2 (`:120-141`); ADR-250 (`:95`, `:166`); ADR-323 (`:68`, `:100`); ADR-347 (`:110`).
- Not opened: `satApplyContinuous()` outside `:2583-2609`, `tests/sim_sat_cold_hysteresis_day.cpp` (ADR-322's gate), the bodies of the tests other than the structure tests at `:429-448`, Alex Wijn's `heating_control.py`, `docs/sat/bench-simulator-1412-20.md`, any heat pump capture.

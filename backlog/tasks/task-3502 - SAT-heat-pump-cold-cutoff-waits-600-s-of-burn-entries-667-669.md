---
id: TASK-3502
title: 'SAT: heat pump cold cutoff waits 600 s of burn (entries 667, 669)'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-17T08:35:19Z'
updated_date: '2026-12-22T23:30:50Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1408000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Register entry 667 (Sergeant D, Q-HPCOLD1 answered B, release 2.0.0): the cold cutoff of a heat pump takes effect only after the running CH burn has lasted 600 s; every other source (gas boiler, hybrid, AUTO) keeps the cold cutoff acting at once. Entry 669 (Robert, release 2.0.0) narrows his own entry 519 and ADR-305 decision 8 for the heat pump only. No code exists yet: satChEnableDecide() (SATchEnable.h:96) has no source or burn-time input, and tests/test_sat_cold_cut_min_burn.py pins the cutoff acting at once. Reuse: satGetMinOnTimeSec() (SATcontrol.ino:511-514, 600 for a heat pump), satMinBurnMs() (:1434-1438), satBandWaitsForMinBurn() (:1458-1464, ADR-343, entry 650).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real code, red on origin/dev then green: a heat pump with a lit flame younger than 600 s keeps CH 1 after the requested setpoint falls to or below the cold setpoint, and the cutoff acts once the flame has burned 600 s, counted from the flame-on edge of the cycle tracker in PWM and in continuous mode alike (entry 683); a hybrid does the same with 180 s (entry 684); with the PWM ignition anchor still 0 the cutoff still acts at flame-on + 600 s
- [x] #2 Host test: gas boiler and AUTO keep the cold cutoff acting at once (entry 519 unchanged for them); a dark flame and a hot-water draw end the wait at once for a heat pump and a hybrid (entry 686)
- [x] #3 Host test: hot water, a boiler fault, SAT off and valves closed keep their existing exits during the 600 s (unchanged exceptions, our reading of entry 667 interpretation 4)
- [x] #4 Mutants: removing the heat pump wait, the source test or the burn clock each fails at least one test
- [x] #5 Entry 669 and ADR-305 decision 8: the narrowing is recorded in the amending ADR (ADR-350 as Proposed by the architect) and the docs say the cold cutoff of a heat pump waits 600 s; no ADR acceptance by this lane
- [ ] #6 Gates: all tests/test_sat_*.py one at a time, python evaluate.py --quick shows no new FAIL, full python scripts/run_tests.py sweep for src, and the combined esp32-combo build; bench AC by the bench-tester (waiver form allowed under Robert's order of 2026-12-17 09:16 for bench only)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Read entries 667, 669, 519, 650, 654, ADR-305 decision 8, ADR-343, SATchEnable.h and the cold cutoff latch (SATcontrol.ino:9057, :9189). 2. Red host tests first (tests/test_sat_cold_cut_min_burn.py gains heat pump cases; its at-once case stays for non-heat-pump sources). 3. Add the source and burn-time input to the CH enable decision: for SAT_SRC_HEAT_PUMP the cold cutoff is held while a CH flame burns for less than satMinBurnMs() from the PWM ignition anchor or the continuous flame-on edge; reuse satBandWaitsForMinBurn(). 4. Open points that stay with Sergeant D (entry 669 interpretation 3, ADR-350 question 3): how the 600 s are counted exactly, hybrid, hot water draw and dark flame inside the 600 s. This lane implements our flagged reading (same count as the band stop, ADR-343; hybrid unchanged at 180 s; existing exits unchanged) and says so in the task notes. 5. Bump prerelease, commit on lane/task-3269-floor, one commit per step.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Citation correction (BlueFlame re-read at origin/dev 7b49de03e; the description above used line numbers of a longer lane tree and of entry 667, written at 4b722b3ba). Correct for 7b49de03e: satMinBurnMs SATcontrol.ino:1448; satPwmColdCutWaitsForMinBurn :1459 (false for flame off or hot water at :1462, return at :1464); satBandWaitsForMinBurn :1472; cold cutoff latch :9026 (_sat_coldCut = satColdCutoffLatched) and satColdCutActive use at :9152; the CH enable caller satSendCH(satChEnableDecide(...)) at :9203; satChEnableDecide itself SATchEnable.h:96.

Earlier recorded decision this task reverses for heat pumps: the comment at SATcontrol.ino:1455 says 'the cold cutoff no longer waits: TASK-3151.4' and 'the other stop paths (cold cutoff ...) never read this'. TASK-3151.4 (entry 519, ADR-305 decision 8) made the cold cutoff act at once for every source; entries 667 (Sergeant D, Q-HPCOLD1 B, 2.0.0) and 669 (Robert, 2.0.0) are later and narrow it for the heat pump only. The code comment changes with the fix.

Bound required by the architect (ADR-350 decision point 3): the PWM anchor _pwm_flameOnMs stays 0 when the request fell before the schedule saw the flame, because the schedule is skipped while the cutoff latch is set; the wait must then fall back to the cycle tracker flame-on edge satCycleGetFlameOnStartMs. Red test: anchor 0, latch set, burn older than 600 s must release the cutoff. Working reading for the open points is Q-HPCOLD2-1 to 4, all A (coordinator ruling 2026-12-17); the code commit stays out of the beta build and off origin/dev until Sergeant D answers or the 24 h clock (2026-12-18 08:13 UTC) expires. ADR-350 is Proposed on origin/dev (c425891cc).

2026-12-19 (otgw-architect): ADR-350 is ACCEPTED (Robert, interactive about 15:1x, relayed by the coordinator: Ja, accepteer ADR-350 (Aanbevolen)). Read the ADR Decision Contract before any code. No code start before the heavy slot and the coordinator's order.

Open code obligations from the three fresh readers: (1) widen the host harness cut in tests/test_sat_cold_cut_min_burn.py to start at the bActive false-to-true edge (about SATcontrol.ino:9011) through satSendCH (about :9486), with the hot-water branch and the other early returns inside it and their inputs stubbed; name the cases that cannot be reached. (2) One red case per guard: the applied-flag hot-water setter (the heat pump variant of test :231 is red without it), the bActive-edge setter for boot, enable and every resume in any mode (PWM-keeping hand-backs included), the iLastSentCH guard, the source gate; plus a drop-before-the-draw case. (3) YAGNI scoped to the PWM ON-phase arming condition ONLY (Robert, register entry 691): leave it out if no host test goes red without it; for any other guard with no red case ask the coordinator first. (4) Bench cases for what the host cannot reach, named for otgw-bench-tester; thermal-safe side effect pinned (safe CS as previous CS in a PWM hold); source change during the hold reads only satMinBurnMs() after the stop edge (heat pump to gas ends once 180 s of burn have passed).

2026-12-22 19:20 (session Openstaande taken): AC1 and AC2 rewritten on Robert's yes (interactive, 19:20: 'Taak 3502 ja'), old and new text shown to him side by side. Reason: the old text was written on 17 December, before entries 683, 684 and 686 and the Accepted ADR-350. Old AC1: '... keeps CH enabled after the requested setpoint falls to or below the cold setpoint, and the cutoff acts once the burn reached 600 s, in PWM (clock from the ignition anchor) and in continuous mode (clock from the flame-on edge)'. Old AC2: 'Host test: gas boiler, hybrid and AUTO source keep the cold cutoff acting at once (entry 519 unchanged for them); flame off keeps acting at once for a heat pump too'. What changed: the PWM clock is the cycle tracker flame-on edge (entry 683), a hybrid waits 180 s (entry 684), a hot-water draw ends the wait at once (entry 686, our advice under the 24 hour rule). AC3 to AC6 unchanged. Coordinator order 19:18: lane wt-3502 on candidate 03c9cb576, SATcontrol.ino held by this lane, class A (refute review and second reader), lands after beta.743; no code and no test run before the candidate is built.

2026-12-22 Robert (interactive, 20:15): "A houden". Question put to him: the refute review found that the ADR-350 design text (a hold tick re-reads only the latch, the flame, hot water and the burn age) breaks the ADR's own Must 'the hold never raises CH from 0 to 1' when a fault stop, closed valves or the summer simmer sends CH 0 during a running wait. Option A (built): the hold reads the last sent CH on every tick, anything that sends CH 0 ends the wait. Option B: setters in the three stop paths. He chose A, with an amendment note on ADR-350. Consequence recorded: a tolerance-band stop that takes effect during the wait ends the wait at once instead of leaving it running.

2026-12-22 implementation (lane/task-3502, base 4984436b4, beta.746): satColdCutHoldStep() and satColdCutSourceWaits() in SATcontrol.ino, satChEnableDecide() gets a sixth required argument coldCutHeld. Host: tests/test_sat_cold_cut_min_burn.py red on the old source (39 tests, 9 failed), 51 tests OK and 16 mutants red on the fix. Register entry 694 (Robert, interactive, 20:15: A houden): the hold reads the last CH sent on every tick. evaluate.py --quick: 118 checks, 0 failed. Class A second read by otgw-architect on a12b9732c: not refuted. Open: full SAT sweep, build, bench.

Evidence per criterion, 2026-12-22. Code: cc786be62 (beta.746), unchanged in src up to the build tip 16e6e0871 (beta.750). tests/test_sat_cold_cut_min_burn.py on 2960171a8 (src equal to the build tip), run 22:40: Ran 51 tests OK, 204 s. Red on the old source (OTGW_SAT_INO at 4984436b4): 39 tests, 9 failed.

AC1: heat pump 600 s in PWM: test_heat_pump_cutoff_waits_600s_of_burn_in_pwm_and_sends_the_previous_cs; in continuous: test_heat_pump_cutoff_waits_600s_of_burn_in_continuous_and_sends_the_continuous_cs; hybrid 180 s, both modes: test_hybrid_cutoff_waits_180s_of_burn; PWM ignition anchor 0: test_the_wait_ends_at_flame_on_plus_600s_when_the_pwm_anchor_was_never_set; a rising request never cuts: test_request_that_rises_during_the_wait_never_cuts.

AC2: gas boiler and AUTO at once: test_gas_boiler_and_auto_cut_at_once; dark flame: test_a_dark_flame_ends_the_wait_at_once and test_an_unlit_heat_pump_is_cut_at_once; hot-water draw: test_a_draw_that_starts_during_the_wait_ends_it and test_heat_pump_cutoff_during_a_draw_is_taken_on_the_first_tick_after_it; first tick after a start or resume: test_a_cold_request_on_the_first_tick_after_a_start_or_resume_acts_at_once (entry 688).

AC3: test_a_stop_path_during_the_wait_ends_it (CH 1 at 99 s, CH 0 from 100 to 300 s, CS 10.0 on the first tick after the stop) and test_a_cold_request_after_a_stop_path_never_raises_ch. Limit: the driver models fault, valves closed and summer as one stop event that sent CH 0; the real stop functions are not in this harness. What is proven is the mechanism they share: the hold reads the last CH sent and never raises it (Robert, interactive 20:15, 'A houden', entry 694). The hot-water exit runs on the real path. Recorded consequence: a tolerance-band stop also ends the wait (test_a_band_stop_after_a_relight_ends_the_cold_wait). Architect second read (a12b9732c, src identical): not refuted; its LOW names the same gap (thermal-safe stop then wait, 60 s continuous flow follow), covered by bench request A.

AC4: 16 mutants, each red: the three named ones are test_mutant_heat_pump_wait_dropped (the wait), test_mutant_auto_source_maps_to_the_heat_pump and test_mutant_every_source_waits (the source test), test_mutant_pwm_anchor_as_the_clock_never_ends (the burn clock); also hybrid_wait_dropped, ch_held_but_cs_forced, start_edge_setter_dropped, hot_water_setter_dropped, last_ch_guard_dropped, dark_flame_exit_dropped, stop_edge_guard_dropped.

AC5: docs/sat/firmware-sat-spec.md:283 (minimum burn of a heat pump first) and :967 (the CH=0 exception); ADR-350 is Accepted (docs/adr/README.md:865 and :1678) and its amendment note of 2026-12-22 is in docs/adr/README.md, same commit cc786be62. This lane accepted no ADR. AC6 open: full SAT run on the build tip, build, bench.

2026-12-23 00:03: scripts/verify_sat_low_load.py was red in the SAT run on 16e6e0871 (rc=2, host compile of its pid probe: SATDebugTln, SAT_PID_DEADBAND and SAT_PID_KP_FACTOR not defined, satPidGatherInputs called with 3 arguments). Older than this task: SATpid.ino is untouched by the stack (git diff 4984436b4 16e6e0871 on it is empty). Probe prelude brought up to date (two constants, one macro, a 3-argument wrapper). After the fix: rc=0, 'SAT low-load: complete; acceptance=blocked; tests=234; xfail=0; blockers=18', 4 contract probes pass, 18 unavailable (they need a boiler or field data, as before).

AC6, bench part: shown per the bench-tester's message of 2026-12-23 00:30, ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md line 2026-12-23 00:30: .76, beta.750, SAT simulation, continuous mode only, satboilercapacity 1, 00:11 to 00:29. Case A gas boiler: target 21 to 5 at flame+91 s, CS=10 and CH=0 at flame+100 s (cut at once). Case B heat pump: target drop at flame+91 s, 'Heating off waits for the 600 s minimum burn' at +100 s, every tick up to +590 s ch=1 and flame=1 and no CS=10, cutoff CS=10 and CH=0 at flame+600 s (10 s tick resolution). 1 run each; evidence bench-76/sat-2026-12-22/r3502.out and r3502_telnet.local. NOT shown on the bench: the PWM case (host test only, tests/test_sat_cold_cut_min_burn.py: a heat pump request sits at the cap and SATcontrol.ino:9289 leaves PWM), hybrid (180 s, host only), a red run on old code, a real boiler; issued, not delivered. AC6 is NOT ticked yet (note typed 00:30): the gate 'full python scripts/run_tests.py sweep' waits for all four steps of the Heap session's run.
<!-- SECTION:NOTES:END -->

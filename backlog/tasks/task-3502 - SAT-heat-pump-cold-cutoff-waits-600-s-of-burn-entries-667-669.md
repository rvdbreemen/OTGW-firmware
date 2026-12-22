---
id: TASK-3502
title: 'SAT: heat pump cold cutoff waits 600 s of burn (entries 667, 669)'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-17T08:35:19Z'
updated_date: '2026-12-22T20:36:34Z'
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
- [ ] #1 Host test on the real code, red on origin/dev then green: a heat pump with a lit flame younger than 600 s keeps CH 1 after the requested setpoint falls to or below the cold setpoint, and the cutoff acts once the flame has burned 600 s, counted from the flame-on edge of the cycle tracker in PWM and in continuous mode alike (entry 683); a hybrid does the same with 180 s (entry 684); with the PWM ignition anchor still 0 the cutoff still acts at flame-on + 600 s
- [ ] #2 Host test: gas boiler and AUTO keep the cold cutoff acting at once (entry 519 unchanged for them); a dark flame and a hot-water draw end the wait at once for a heat pump and a hybrid (entry 686)
- [ ] #3 Host test: hot water, a boiler fault, SAT off and valves closed keep their existing exits during the 600 s (unchanged exceptions, our reading of entry 667 interpretation 4)
- [ ] #4 Mutants: removing the heat pump wait, the source test or the burn clock each fails at least one test
- [ ] #5 Entry 669 and ADR-305 decision 8: the narrowing is recorded in the amending ADR (ADR-350 as Proposed by the architect) and the docs say the cold cutoff of a heat pump waits 600 s; no ADR acceptance by this lane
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
<!-- SECTION:NOTES:END -->

---
id: TASK-3502
title: 'SAT: heat pump cold cutoff waits 600 s of burn (entries 667, 669)'
status: To Do
assignee: []
created_date: '2026-12-17T08:35:19Z'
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
- [ ] #1 Host test on the real code, red on origin/dev then green: a heat pump with a lit CH burn younger than 600 s keeps CH enabled after the requested setpoint falls to or below the cold setpoint, and the cutoff acts once the burn reached 600 s, in PWM (clock from the ignition anchor) and in continuous mode (clock from the flame-on edge)
- [ ] #2 Host test: gas boiler, hybrid and AUTO source keep the cold cutoff acting at once (entry 519 unchanged for them); flame off keeps acting at once for a heat pump too
- [ ] #3 Host test: hot water, a boiler fault, SAT off and valves closed keep their existing exits during the 600 s (unchanged exceptions, our reading of entry 667 interpretation 4)
- [ ] #4 Mutants: removing the heat pump wait, the source test or the burn clock each fails at least one test
- [ ] #5 Entry 669 and ADR-305 decision 8: the narrowing is recorded in the amending ADR (ADR-350 as Proposed by the architect) and the docs say the cold cutoff of a heat pump waits 600 s; no ADR acceptance by this lane
- [ ] #6 Gates: all tests/test_sat_*.py one at a time, python evaluate.py --quick shows no new FAIL, full python scripts/run_tests.py sweep for src, and the combined esp32-combo build; bench AC by the bench-tester (waiver form allowed under Robert's order of 2026-12-17 09:16 for bench only)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Read entries 667, 669, 519, 650, 654, ADR-305 decision 8, ADR-343, SATchEnable.h and the cold cutoff latch (SATcontrol.ino:9057, :9189). 2. Red host tests first (tests/test_sat_cold_cut_min_burn.py gains heat pump cases; its at-once case stays for non-heat-pump sources). 3. Add the source and burn-time input to the CH enable decision: for SAT_SRC_HEAT_PUMP the cold cutoff is held while a CH flame burns for less than satMinBurnMs() from the PWM ignition anchor or the continuous flame-on edge; reuse satBandWaitsForMinBurn(). 4. Open points that stay with Sergeant D (entry 669 interpretation 3, ADR-350 question 3): how the 600 s are counted exactly, hybrid, hot water draw and dark flame inside the 600 s. This lane implements our flagged reading (same count as the band stop, ADR-343; hybrid unchanged at 180 s; existing exits unchanged) and says so in the task notes. 5. Bump prerelease, commit on lane/task-3269-floor, one commit per step.
<!-- SECTION:PLAN:END -->

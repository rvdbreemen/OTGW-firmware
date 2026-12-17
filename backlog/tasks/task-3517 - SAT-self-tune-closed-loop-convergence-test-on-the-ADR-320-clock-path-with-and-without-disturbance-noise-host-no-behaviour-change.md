---
id: TASK-3517
title: >-
  SAT self-tune: closed-loop convergence test on the ADR-320 clock path, with
  and without disturbance noise (host, no behaviour change)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T21:15:00Z'
updated_date: '2026-12-17T21:15:00Z'
labels:
  - sat
  - self-tune
  - test
dependencies: []
priority: medium
ordinal: 1440000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/test_sat_tuner_convergence.py (TASK-1883) runs the plant without a clock, so the tuner takes the clockless ADR-260 path (fixed 0.05 step, reason no_clock_legacy; the test's own comment at its source() function says so). The field path with a valid clock (ADR-320: day-part balanced offset E, step clamp(0.8*|E|/g, 0.05, 0.20), window emptied after a step) has no closed-loop convergence test. This task adds one on the same TASK-1883 plant model with a stub local clock, and adds hourly random disturbance noise to measure whether the coefficient settles or keeps wandering. It is the 'old schedule' half of TASK-3509 AC3 and feeds TASK-3508 AC4. Test only: no change to the tuner.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Closed-loop test on the TASK-1883 plant with a valid stub clock: every decision runs on the ADR-320 clock path (no no_clock_legacy), the real satCurveShape() feeds the tick shape
- [x] #2 Noise-free scenarios (raise 1.0->1.8, lower 2.6->1.4, already right): the convergence predicate of TASK-1883 holds (first move toward c_true, no direction change, final within the band tolerance, no step in the last 15 days)
- [x] #3 Noise scenarios: steps, sign flips, longest same-direction run and the spread of the coefficient over the last 30 days printed per seed over at least 5 seeds; the numbers and their noise floor recorded in the task notes
- [x] #4 Mutant check: a sign-flipped clock-path step fails the predicate
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17, tests/test_sat_tuner_convergence_clock_3514.py, 3 tests OK in 2.6 s (g++ -O2). Real pure+glue tuner blocks, real satCalcHeatingCurve() and satCurveShape(), firmware constants (ADR-320 option B), stub clock following the simulated minutes, TASK-1883 1R1C plant and fixture PI. Every run asserts no no_clock_legacy decision and at least one SATTUNEP record (AC1).

AC2 noise-free, TASK-1883 predicate holds on the clock path: raise_1.0_to_1.8 final 1.77, 4 steps [0.20,0.20,0.20,0.17], last step day 1, 0 direction changes; lower_2.6_to_1.4 final 1.40, 6 steps of 0.20, last step day 2; already_right 0 steps. The clock path reaches c_true in 1-2 days, the clockless path of TASK-1883 needs 10-20 days at 0.05.

AC3 noise measurement (c_true 1.8, start 1.0, 120 days, outside 0 +- 3 C daily sine, seeds 1-5, an hourly random heat disturbance uniform in +-amp K/h added to the room). amp 0.0 and 0.1: 4 steps, 0 flips, settles (tail-30-day sd 0.000) in all 5 seeds. amp 0.2: 4 of 5 seeds settle; seed 5 has 6 steps, 2 flips, tail range [1.64,1.81]. amp 0.4: no seed settles: 22-38 steps, 14-26 flips, 8-16 steps in the last 60 days, longest same-direction run 4-5, tail-30-day range about 1.58-2.03 (sd 0.058-0.101); the final value is inside the band tolerance (0.20) in all 5 seeds. Reading: the tuner does not diverge, it hunts in a limit cycle of about +-0.2 around c_true once the hourly disturbance is large enough to push the 12-hour day-part median E past the 1.0 C band. Noise floor: the threshold sits between 0.2 and 0.4 K/h on this plant (K 0.1/h, PI Kp 4 Ki 0.4); what limits the number is the 12-hour window and the 0.05 minimum / 0.20 cap step. How large real disturbances are is not known from this model: field data from TASK-3508's step history decides whether this matters on real houses.

AC4 mutant: the clock-path step sign flipped fails the predicate in both scenarios (raise: final 0.10, first move away; lower: final 5.00, first move away).

Renumbered from TASK-3514 on 2026-12-17: that id was taken on dev by the feature-parity epic (bb974ffad) while this work ran.

The test file is tests/test_sat_tuner_convergence_clock_3515.py (renamed from ..._3514.py with the task id).

2026-12-17: OptionBComparison now also runs option C (converge then slow follow, test-only substitution of the band and step lines in satTuneDecideClock). Numbers for A/B/C are in TASK-3509 notes; test passes (Ran 1 test in 34.9 s, OK).

Renumbered from TASK-3515 on 2026-12-17 (merge of origin/dev): dev gave TASK-3515 to another task while this work ran. Code comments, tests and docs now say TASK-3517; older notes in TASK-3508/3509 and the coordinator handoff still say TASK-3515.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed-loop convergence test on the ADR-320 clock path added (tests/test_sat_tuner_convergence_clock_3514.py, 3 tests OK). AC1: every run asserts no no_clock_legacy decision and a SATTUNEP record; real satCurveShape() feeds the tick shape. AC2: TASK-1883 predicate holds noise-free (raise final 1.77 in 4 steps by day 1; lower final 1.40 in 6 steps by day 2; already-right 0 steps). AC3: noise numbers over 5 seeds at 0/0.1/0.2/0.4 K/h in the notes; settles up to 0.1, hunts +-0.2 around c_true at 0.4 (22-38 steps, 14-26 flips per 120 days), never leaves tolerance at the end. AC4: sign mutant on the clock-path step fails both scenarios. Test only, no firmware change. Follow-up: TASK-3508 field data, TASK-3509 question.
<!-- SECTION:FINAL_SUMMARY:END -->

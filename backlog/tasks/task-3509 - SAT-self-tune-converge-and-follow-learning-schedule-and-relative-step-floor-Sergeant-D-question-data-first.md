---
id: TASK-3509
title: >-
  SAT self-tune: converge-and-follow learning schedule and relative step floor
  (Sergeant D question, data first)
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-17T16:15:00Z'
updated_date: '2026-12-22T01:38:27Z'
labels:
  - sat
  - parked
milestone: 2.1.0
dependencies:
  - TASK-3508
priority: low
ordinal: 1414000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Lesson from VTherm 13.0.0-alpha1 auto-TPI: a geometric update Kint*=ratio^(1/(w+1)) with ratio bounded [0.5,2] and weight w=min(n+2,50) (scale-invariant, shrinking step), a completion state, then only a slow EMA follow (auto_tpi_manager.py:1057-1062, 448-470, 1367-1444). Ours: step = clamp(0.8*|E|/g, 0.05, 0.20) (SATcurveTune.h:76-78, ADR-320), indefinitely; the 0.05 floor and 0.20 cap are absolute, so the minimum step is 10 % at coefficient 0.5 and under 2 % at 3.0 (range 0.1-5.0). This task turns TASK-3508's field data into one Sergeant D question; it changes SAT behaviour, so no code before his answer (or the 24 h rule) and a recorded register entry. Check every relevant register entry on the tuner (ADR-205/228/260/319/320 and the entries they cite) before drafting.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Question drafted from TASK-3508 evidence, naming the relevant register entries and whether each agrees; options A keep ADR-320 as is, B shrinking step / relative floor, C converge then slow follow; each with consequence and file:line; queued in open-questions.md
- [x] #2 Answer (or SD-AUTO decision after 24 h) recorded in the register before implementation
- [ ] #3 If B or C: implemented with a superseding or amending ADR, host test showing the old schedule wanders and the new one settles on the TASK-1883 plant model, and a bench soak line in the build ledger
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Part of the feature-parity epic TASK-3514 (2026-12-17): this task closes a VTherm 13.0 / SAT 5.1.0 parity gap and counts toward re-scoring the comparison tables.

Picked up 2026-12-17 19:22 UTC on Robert's direct instruction in session 01PxtYRTnaMA3sEabz8p4Lnp (interactive): 'Voer dit advies uit' on the recommendation 'eerst de confidence-telemetrie bouwen (geen gedragswijziging), daarna TASK-3509 aan Sergeant D voorleggen met de TASK-3514-cijfers. Optie B (krimpende stap) kan ik vooraf in dezelfde test simuleren, zodat de vraag oud tegen nieuw laat zien.' (TASK-3514 there = the clock-path convergence test, now TASK-3515.) Scope of this pick-up: simulate option B in the TASK-3515 harness and draft the Sergeant D question; no firmware behaviour change before his answer or the 24 h rule. The epic TASK-3514 park (18:47 UTC) is noted; this instruction is later and specific to this task.

Simulation evidence (tests/test_sat_tuner_convergence_clock_3515.py OptionBComparison, TASK-1883 plant model, c_true 1.8, start 1.0, 120 days, means over 5 seeds; hourly noise amplitude in K). A = today's ADR-320 clock path (SATcontrol.ino:7355 step clamp(0.8*|E|/g, 0.05, 0.20), SATcurveTune.h:76-78). B = VTherm-style shrinking step: the sized step times 1/(w+1), w = min(n+2, 50) steps taken. C = converge then slow follow: today's step until 48 decisions in a row inside the band (SATcontrol.ino:7345), then latched a quarter of the sized step clamped 0.01..0.05. B and C are test-only source substitutions; the firmware is unchanged.

Columns: noise | option | steps | sign flips | steps after day 60 | tail-30-day sd | max tail error | days to within 0.2. noise 0.0: A 4.0/0/0/0.000/0.03/1; B 15.6/0/0/0.000/0.16/7; C 4.0/0/0/0.000/0.03/1. noise 0.2: A 4.4/0.4/0.4/0.010/0.16/1; B 24.2/0/2.2/0.005/0.09/7; C 4.2/0.2/0.2/0.004/0.04/1. noise 0.4: A 28.8/19.4/12.4/0.082/0.23/1; B 34.8/5.6/7.8/0.006/0.04/7; C 20.6/9.4/8.6/0.034/0.09/1. noise 0.6: A 58.6/39.2/27.2/0.126/0.42/1; B 53.2/18.0/19.2/0.011/0.07/6; C 45.4/25.6/19.4/0.039/0.12/1.

Tracking (true coefficient 1.8 -> 1.4 on day 60, noise 0.2, days until within 0.2 of 1.4, 5 seeds): A [1,0,1,0,0]; B [6,7,9,11,7]; C [3,4,3,2,3]. Reading: A settles fastest and follows fastest but hunts +/-0.2 once the hourly noise reaches 0.4 K; B is the quietest but needs a week to settle and 6-11 days to follow a real change; C keeps A's first-day settle, halves A's tail spread at noise 0.4-0.6 and follows a real change in 2-4 days. Limits: one plant model, synthetic white hourly noise, no manual changes, no season drift; C's 48 h and 0.01..0.05 are untuned guesses.

DRAFT question for Sergeant D (to be posted by the coordinator; this session has no Discord and the register submodule docs/sat/decisions is not checked out here, so the agreement column below is from the ADR texts only and must be checked against the register before posting): 'Hi George, a question about the curve self-tune step size. Today (ADR-320) every step is sized from the balanced offset, 0.05 to 0.20 (SATcontrol.ino:7355, SATcurveTune.h:76-78). In a simulation with noisy rooms it settles in a day but then keeps hunting by about +/-0.2 around the right value. Options: A) keep it as it is: fastest to settle and to follow a real change (0-1 day), but hunts in noisy homes (tail spread 0.08 at 0.4 K noise). B) shrink the step as steps accumulate, like VTherm: quietest (spread 0.006) but needs about a week to settle and 6-11 days to follow a real change, e.g. after insulation work. C) keep today's step until the room has held inside the band for 48 decisions, then take quarter-size steps (0.01-0.05) until a manual change resets it: settles in a day, spread 0.03, follows a real change in 2-4 days. We recommend C. Which do you prefer: A, B or C?'

Register entries the question touches (numbers from ADR-319/320/260, not read in the register here): 167 (max 0.2 per change: A/B/C all stay within it), 168 (thermal lag 60-72 h: C's 48-decision settle gate is shorter than that, check), 423 (fixed step and empty window; ADR-319:55 notes Robert departed from it), 586 (step sized, max 0.2: B and C change the sizing, needs his OK), 587, 588 ('tunen zoals nu', no-clock path: untouched by A/B/C), 589 (cap 0.20 not 0.40: kept), 590, 591 (Robert B on ADR-319), 329 and 367 (ADR-260). C's 0.01 floor sits under SAT_CT_STEP_MIN 0.05; if an entry fixes 0.05 as the minimum step, C conflicts with it and the question must say so. AC1 stays open until the coordinator has checked these entries and queued the question in docs/sat/decisions/open-questions.md.

2026-12-17 ~20:50 UTC: handoff with the draft question, the register-check steps and the evidence delivered to the coordinator session 'The boss' (session_01PxtYRWDutqAEYn6i5QZJDw) on Robert's 'Vraag laten posten' / 'The boss'. AC1 waits for the coordinator's register check, Q-id and Discord link.

2026-12-17 merge of origin/dev: TASK-3515 (convergence test) is now TASK-3517 and TASK-3516 (confidence telemetry) is now TASK-3518; dev reused the old ids. The test file is tests/test_sat_tuner_convergence_clock_3517.py.

DECISION 2026-12-17 (Robert, interactive in BlueFlame's CLI, relayed by BlueFlame at 23:36 and by the coordinator at 23:37; the author saw neither dialog): Q-STUNE2 answered with option A for 2.0.0, in his words 'Optie A voor 2.0.0': the self-tune step stays as built in ADR-320 (step = clamp(0.8*|E|/g, 0.05, 0.20)). Consequence: no question to Sergeant D tonight; option C (a relative step floor) stays a parked 2.1.0 candidate. This note changes no scope of this task by itself; the task owner decides what in the task text it replaces.

2026-12-19 otgw-docs, interpretation (ours, not his words): asked how to record that AC1 and AC2 are moot for 2.0.0 by his 'Optie A voor 2.0.0' (register entry 689, the decision above), Robert answered interactively, typed, relayed by the coordinator: 'Ik accepteer dit ga door'. We read it as accepting the offered form, a waiver with his words, for AC1 and AC2 only. The time in the two lines below is 15:47, the minute he gave in the relay ('about 15:47'), not a measured clock. Risk that stays: none known for 2.0.0 (the step stays as built in ADR-320). Follow-up: the question about a relative step floor or converge-then-follow (options B and C) stays open for 2.1.0. AC3 is not waived: it is conditional on B or C and stays open, so this task stays In Progress with milestone 2.1.0.

Waiver AC1 (Robert, interactive 15:47): "Ik accepteer dit ga door" for "Question drafted from TASK-3508 evidence, naming the relevant register entries and whether each agrees; options A keep ADR-320 as is, B shrinking step / relative floor, C converge then slow follow; each with consequence and file:line; queued in open-questions.md"
Waiver AC2 (Robert, interactive 15:47): "Ik accepteer dit ga door" for "Answer (or SD-AUTO decision after 24 h) recorded in the register before implementation"

2026-12-22 otgw-docs: back to To Do, milestone 2.1.0, parked. AC1 and AC2 ticked only as Robert's recorded waiver in these notes allows (option A for 2.0.0, register entry 689). AC3 stays open: options B and C wait for field evidence.
<!-- SECTION:NOTES:END -->

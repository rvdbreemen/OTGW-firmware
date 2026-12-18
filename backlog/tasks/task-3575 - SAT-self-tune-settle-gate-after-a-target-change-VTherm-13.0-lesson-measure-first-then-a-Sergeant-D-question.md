---
id: TASK-3575
title: >-
  SAT self-tune: settle gate after a target change (VTherm 13.0 lesson), measure
  first, then a Sergeant D question
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-18T13:23:00Z'
updated_date: '2026-12-18T13:23:00Z'
labels:
  - sat
  - self-tune
  - research
dependencies: []
priority: low
ordinal: 1468000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
VTherm 13.0.0-alpha1 auto-TPI does not learn until about 3 x the cycle time has passed after a setpoint change and the room is within 0.3 C of the target (read once in auto_tpi_manager.py at commit c269d8a by one reader on 2026-12-17; line numbers not verified, open them again before citing). Our curve self-tune has no such gate: the exclusion reasons (SATcurveTune.h:91-95) cover DHW, sun, PWM, flame off, min modulation, coefficient change, few ticks, no room, diagnostics events and SAT off, but not a target change. Hours right after a setpoint step (a schedule, a preset, a night setback) feed the day-part balanced offset E of the ADR-320 clock path. Sergeant D's warm-up/floating phase split (entry 306, ADR-228/230) may already be meant to absorb that transient, so a gate can conflict with his design. Data first: no behaviour change before his answer or the 24 h rule. Robert, 2026-12-17: 'Maak taken voor de settle gate en OLS-identificatie'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host simulation on the TASK-3517 clock-path harness (tests/test_sat_tuner_convergence_clock_3517.py) with a daily setpoint schedule (e.g. 21 C day / 17 C night, and a preset step): steps, sign flips and final error with and without a test-only settle gate (exclude counted hours until N hours after a target change of >= 0.5 C and |error| <= 0.3 C), over at least 5 seeds; numbers and noise floor in the notes
- [ ] #2 Field check: in at least one tester capture with a setpoint schedule, the share of counted tuner hours that fall within N hours after a target change, and their E against the other hours
- [ ] #3 Question drafted for Sergeant D naming entries 306 and the ADR-228/230/320 entries and whether each agrees; options (A no gate, the phase split covers it; B gate as above; C gate only on downward steps), each with consequence, file:line and the simulation numbers; handed to the coordinator for the register check and open-questions.md
- [ ] #4 Answer (or SD-AUTO after 24 h) recorded in the register before any implementation; if B or C: new exclusion reason with its per-reason counter, host test, docs/api update, bench soak line
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Renumbered from TASK-3572 on 2026-12-18: dev gave TASK-3572 to another task in the same hour (the id collision of parallel lanes); PR rvdbreemen/OTGW-firmware#724 still names TASK-3572.
<!-- SECTION:NOTES:END -->

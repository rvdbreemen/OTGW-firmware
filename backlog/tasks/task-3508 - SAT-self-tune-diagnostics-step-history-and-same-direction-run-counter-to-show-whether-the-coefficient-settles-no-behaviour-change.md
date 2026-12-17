---
id: TASK-3508
title: >-
  SAT self-tune diagnostics: step history and same-direction run counter, to
  show whether the coefficient settles (no behaviour change)
status: To Do
assignee: []
created_date: '2026-12-17T16:15:00Z'
updated_date: '2026-12-17T18:41:00Z'
labels:
  - sat
  - diagnostics
  - self-tune
dependencies: []
priority: medium
ordinal: 1413000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Lesson from VTherm 13.0.0-alpha1 auto-TPI: its learning has a growing weight w=min(n+2,50), a trend counter of consecutive same-direction steps, and a completion state (15 Kint windows with |trend|<5 and 50 Kext samples), after which only a slow EMA may follow (auto_tpi_manager.py:448-470, 1057-1067, 1367-1444). Our curve self-tune (SATcurveTune.h, ADR-320) steps by clamp(0.8*|E|/g, 0.05, 0.20) (SATcurveTune.h:76-78) for as long as it runs; no converged state or oscillation counter was found in SATcurveTune.h. Before any behaviour question, measure: expose per-step history (time, old/new coefficient, step, sign, day-part mix) and a same-direction run counter on REST/MQTT and the SATTUNE log, then analyse at least two testers' multi-week captures for settling versus wandering. Diagnostic only: no change to the tuner decision or to CS/MM/CH.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Step history ring (at least the last 16 steps: time, old and new coefficient, step size, sign) and a same-direction run counter on REST /api/v2/sat and MQTT, persisted across reboot
- [ ] #2 Host test: identical tuner decisions and CS/MM/CH output with and without the diagnostics, on the existing self-tune fixtures
- [ ] #3 Field analysis of at least two testers' captures of 2+ weeks: per unit the coefficient path, step count, sign flips and whether it settles, with the numbers and their noise floor in the task notes
- [ ] #4 Conclusion recorded: either no convergence problem (close TASK-3509 as not needed), or the evidence handed to TASK-3509 for the Sergeant D question
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Part of the feature-parity epic TASK-3514 (2026-12-17): this task closes a VTherm 13.0 / SAT 5.1.0 parity gap and counts toward re-scoring the comparison tables.
<!-- SECTION:NOTES:END -->

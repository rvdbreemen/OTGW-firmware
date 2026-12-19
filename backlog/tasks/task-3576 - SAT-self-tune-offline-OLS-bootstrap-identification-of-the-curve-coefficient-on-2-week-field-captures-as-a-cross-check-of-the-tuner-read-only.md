---
id: TASK-3576
title: >-
  SAT self-tune: offline OLS + bootstrap identification of the curve coefficient
  on 2+ week field captures, as a cross-check of the tuner (read-only)
status: To Do
assignee: []
created_date: '2026-12-18T13:23:00Z'
updated_date: '2026-12-19T13:41:50Z'
labels:
  - sat
  - self-tune
  - research
milestone: 2.1.0
dependencies:
  - TASK-3508
priority: low
ordinal: 1469000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-1883 built an exploratory offline identification (docs/sat/research/heat-loss-id/heat_loss_id.py; report docs/sat/research/heat-loss-identification-2026-11-13.md): OLS on dT = g(Tout-Tin) + B*u + q per cycle bin, with VTherm's guards (0<g<1, B>0, condition number < 1000, >= 40 cycles, 70/30 chronological split) and a bootstrap interval. On 31.5 h of gruijter data the full model failed the g guard and the q=0 variant gave c* 0.40 with 95 % CI [-1.40, 2.57]: too short to separate 1.12 from 1.8. Its own 'not verified' list: one house, heat proxy assumed, no long data. This task runs the same method on the long captures that TASK-3508 AC3 needs anyway, and compares the identified coefficient with the self-tune coefficient path from the TASK-3508 step history: an independent check whether the tuner settles on the right value. Read-only and offline: nothing is written to a device. Robert, 2026-12-17: 'Maak taken voor de settle gate en OLS-identificatie'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Before extending: re-check the TASK-1883 library choice (numpy, statsmodels/arch upgrade path) against current releases per the reuse-open-source directive; record the choice and why in the notes
- [ ] #2 heat_loss_id.py runs on at least two testers' captures of 2+ weeks (the TASK-3508 AC3 set): per unit the identified coefficient with its bootstrap 95 % interval, the guard results, the hold-out RMSE against the zero model, and the heat proxy used; results labelled exploratory
- [ ] #3 Per unit the identified coefficient compared with the self-tune coefficient path (step history / sat/curve_tune MQTT): inside or outside the interval, and whether the interval is narrow enough (target: half-width <= 0.2, the tuner's band tolerance) to judge the tuner at all
- [ ] #4 If useful, wired into the analyze-capture pipeline as an optional exploratory section; no firmware change in this task (an on-device estimate would be a separate task and decision)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Renumbered from TASK-3573 on 2026-12-18: dev gave TASK-3573 to another task in the same hour (the id collision of parallel lanes); PR rvdbreemen/OTGW-firmware#724 still names TASK-3573.
<!-- SECTION:NOTES:END -->

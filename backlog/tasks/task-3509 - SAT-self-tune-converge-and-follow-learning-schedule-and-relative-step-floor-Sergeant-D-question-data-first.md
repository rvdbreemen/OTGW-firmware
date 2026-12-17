---
id: TASK-3509
title: >-
  SAT self-tune: converge-and-follow learning schedule and relative step floor
  (Sergeant D question, data first)
status: To Do
assignee: []
created_date: '2026-12-17T16:15:00Z'
updated_date: '2026-12-17T18:41:00Z'
labels:
  - sat
  - self-tune
  - needs-maintainer-ok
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
- [ ] #1 Question drafted from TASK-3508 evidence, naming the relevant register entries and whether each agrees; options A keep ADR-320 as is, B shrinking step / relative floor, C converge then slow follow; each with consequence and file:line; queued in open-questions.md
- [ ] #2 Answer (or SD-AUTO decision after 24 h) recorded in the register before implementation
- [ ] #3 If B or C: implemented with a superseding or amending ADR, host test showing the old schedule wanders and the new one settles on the TASK-1883 plant model, and a bench soak line in the build ledger
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Part of the feature-parity epic TASK-3514 (2026-12-17): this task closes a VTherm 13.0 / SAT 5.1.0 parity gap and counts toward re-scoring the comparison tables.
<!-- SECTION:NOTES:END -->

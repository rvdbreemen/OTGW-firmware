---
id: TASK-3236
title: >-
  SAT self-tune ADR-319 unit 1: closed-loop replay with the real phase logic
  (gate for the model numbers)
status: To Do
assignee: []
created_date: '2026-12-03T22:09:55Z'
labels:
  - sat
  - self-tune
  - adr-319
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1234000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-319 unit 1 of 4, milestone 2.0.0 (Robert 2026-12-03 23:06 'Scope 2.0.0'; 23:04 'Bouw het gewoon'). Extend scripts/sat_selftune_replay.py so the decision runs through the REAL compiled satTuneCloseDay() phase logic plus the ADR-319 day-part rule, on the 10 field runs of OTGW-field-data/_comms/selftune_sweep_2026-11-29 and the stitched indigo series. Design note: OTGW-field-data/_comms/selftune_daypart_design_2026-12-03.md sections 3, 5.2 and 6. The tuner-level model had no phase veto; this replay decides whether the decide rate holds.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Replay compiles the real satTuneCloseDay() of today's code and reports per run: decide count, sign, step/needed, reason histogram (phases_disagree, inside_band)
- [ ] #2 Same replay on the ADR-319 rule reports the same columns; old vs new table in the task notes
- [ ] #3 Decide rate with the real phase veto is stated next to the model's (design note section 6); if it collapses (fewer than half the model's decisions) the coordinator is told before unit 2 lands (entry 303 question)
- [ ] #4 Script and outputs committed with the command line in the task notes
<!-- AC:END -->

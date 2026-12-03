---
id: TASK-3236
title: >-
  SAT self-tune ADR-319 unit 1: closed-loop replay with the real phase logic
  (gate for the model numbers)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T22:09:55Z'
updated_date: '2026-12-03T22:51:19Z'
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
- [ ] #5 Report, with the real phase logic, how often a house that is already right is moved at 6 h against 12 h (paired seeds, >=300 runs, spread)
- [ ] #6 Report the decide rate with and without the ADR-228 veto, and how often few_parts holds at 6 h
- [ ] #7 Report per after-step variant (empty, Sweep v4 shift, lag-scaled shift, wait 24 h) days to within 0.1, reached %, overshoot and direction changes, per thermal lag (first-order and two-mass), each number labelled model or measured
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 23:5x re-cut (otgw-architect, per coordinator 23:44/23:46/23:47/23:51): main candidate is ADR-320 = Robert's Sweep v4 (6 counted hours; decide with >=6 counted hours over >=2 day-parts; after a step shift stored hours by step x shape/4 and keep them, next decision after 2 new counted hours; cap 0.20 per Robert DM 'A'; ADR-228 phase veto kept; day-part by hour start, midpoint as variant). Comparison: ADR-319 variant (12 h, emptied). Method = the architect's validation points a-h relayed by the coordinator 23:51 (closed loop with simulated plant and the real tuner, thermal lag per entry 168, lag-scaled shift and wait-24h candidates, correlated weather, veto on/off, loss criteria agreed before the run). Entry 552 asks for this replay before a shorter window; it gates TASK-3237.
<!-- SECTION:NOTES:END -->

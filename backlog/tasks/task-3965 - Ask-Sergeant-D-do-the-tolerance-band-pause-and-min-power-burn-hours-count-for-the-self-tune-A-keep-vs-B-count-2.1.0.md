---
id: TASK-3965
title: >-
  Self-tune steep starts: consider counting the band pause and min-power burn
  hours only when a unit with self-tune on gets stuck (no question to Sergeant D
  now)
status: To Do
assignee: []
created_date: '2026-12-30 14:38'
updated_date: '2026-12-30T14:40:00Z'
labels:
  - sat
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3961 (Claude-dev-2, report OTGW-field-data/_comms/research-3961-selftune-steep_2026-12-30/report.md). Two mechanisms make the self-tune stay too steep at starts 3.0 and 5.0: the ADR-250 tolerance band turns CH off at 0.1 C too warm, so the band pause counts as min_mod (72-83 % of the control ticks); and after a pause SAT drops from PWM to continuous for about 6 min (17.6 % at start 2.0). Evidence: 3 runs replayed; without the band, starts 3.0/5.0 end at 0.80; when band pauses and minimum-power burn hours count, 20/20 runs end at 0.68-0.80. Small importance (20 of 1175 full hours in real data). Question to Sergeant D (2.1.0): A keep as is vs B let both count when the room is between 0.1 C too cold and 0.3 C too warm; changes register entries 174, 502, 513. Only after replay of real recordings.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A question for Sergeant D is drafted and recorded in open-questions.md after the replay of real recordings.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 Claude-dev-2 changed his advice from B to A (no question to Sergeant D now): in telemetry 10 units report their curve slope value; one is at 3.80 (self-tune off there), the rest 2.70/2.80; no recorded unit is in the situation; harm 0.1 C; his simulated rule was wider than the proposed one and the proposed rule was not run (the cause and the control run without the tolerance band stand). Low priority: only pick this up if a unit with self-tune on gets stuck. Conditions for B (count band pauses and min-power burn hours): gas boiler only, after TASK-3948, first replay of real recordings, and decision 174 is Robert's so he must know.
<!-- SECTION:NOTES:END -->

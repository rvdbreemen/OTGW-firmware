---
id: TASK-3965
title: >-
  Ask Sergeant D: do the tolerance band pause and min-power burn hours count for
  the self-tune (A keep vs B count, 2.1.0)
status: To Do
assignee: []
created_date: '2026-12-30 14:38'
updated_date: '2026-12-30T14:38:00Z'
labels:
  - sat
  - needs-sergeant-d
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

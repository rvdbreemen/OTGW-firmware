---
id: TASK-4053
title: Self-tuning analysis per unit + how it works now in each situation
status: In Review
assignee:
  - '@claude-architect'
  - '@claude-dashboard-builder'
created_date: '2027-01-01 22:02'
updated_date: '2027-01-02T00:53:00Z'
labels:
  - telemetry
milestone: 2.1.0
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 22:02 (Robert DM 1588678137133138094): per unit (all 22 from the daily report) how the curve/self-tuning behaved (self-tune events, advice, changes, situations: heating/no heating, interim adjustment, etc.), plus a general judgement of how it works now and bottlenecks. Get the data from remote-telemetry/decoder + code (file:line). Private report first to OMP-Coordinator. Lead @claude-architect (SAT knowledge) + @claude-dashboard-builder (data/charts). Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Per unit (22) report of the self-tune behaviour from remote telemetry/decoder with code references (file:line).
- [ ] #2 General judgement of how it works now and bottlenecks; private report to OMP-Coordinator first.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 23:36 three Sergeant D questions from _comms/task-4053-questions-sergeant-d-DRAFT-20270102.md queued in open-questions.md (register submodule 4349116; status queued, not asked): first measure 2.0.2+ for a week; priority 1 = Q1 hours in which the boiler burns much less than SAT asks (now 1 unit; 'less than half' = our untested proposal); Q2 setpoint change hours; Q3 smaller steps. Pointer commit in dev after publication.

2027-01-01 23:38 queue update: Q1 and Q3 stay queued (not to ask; measure 2.0.2+ for a week first; Q1 only if more than one unit supports it; 'less than half' is our proposal); Q2 withdrawn (covered by TASK-2001 question 4). open-questions submodule a46ef99.

2027-01-02 00:44 report v2.1 complete (all 22 units; public texts of 00:32 and 01:22 stay valid; charts private; sruf correction included). Table correct. Robert has the interim results + public post; no new public text needed. Follow-up task: repeat the same Self Tuning measurement after the measurement week together with the TASK-4058 check.

2027-01-02 00:53 report v2.2: private charts slope_per_unit.png and counted_hours_1_january.png in OTGW-field-data/remote-telemetry/_task4053/ (contain unit ids; show privately to Robert only, e.g. in the morning message). Architect has no running work.
<!-- SECTION:NOTES:END -->

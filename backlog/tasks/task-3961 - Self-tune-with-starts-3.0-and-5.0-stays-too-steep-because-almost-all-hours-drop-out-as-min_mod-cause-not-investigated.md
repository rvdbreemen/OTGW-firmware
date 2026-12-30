---
id: TASK-3961
title: >-
  Self-tune with starts 3.0 and 5.0 stays too steep because almost all hours
  drop out as min_mod (cause not investigated)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-30T14:05:00Z'
updated_date: '2026-12-30T15:12:05Z'
field_updated_at:
  status: '2026-12-30T15:12:05.506Z'
  assignee: '2026-12-30T15:11:37.511Z'
  content: '2026-12-30T15:11:48.336Z'
labels:
  - sat
  - research
dependencies: []
priority: low
workflow_history:
  - at: '2026-12-30T15:11:37Z'
    from: To Do
    status: In Progress
  - at: '2026-12-30T15:11:48Z'
    checked: {ac: [1]}
  - at: '2026-12-30T15:12:05Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Claude-architect noted: the self-tune at starts 3.0 and 5.0 (and one of the six runs with start 2.0) stays too steep, also with the current code, because almost all hours drop out as min_mod. The cause is not investigated. 2.1.0, no hurry.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The cause is investigated and recorded; a follow-up or fix is named.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Cause, start 3.0 and 5.0: the tolerance band (ADR-250) switches CH off at 0.1 C above the target, before the flow is 3.0 C over the request for 60 s, so PWM never starts (ADR-305). Only PWM ticks of a gas boiler are exempt from min_mod (ADR-231). The pause ticks (CH off, modulation 0) count as min_mod: 72 % and 83 % of the ticks, where an hour may lose 10 %.

Cause, start 2.0 (one run of six): SAT leaves PWM for continuous mode 784 times in 24 days, 780 of them with an off time of 0. In continuous mode the burner runs at minimum power, which counts as min_mod: 17.6 % of the ticks. The tuning is slow here, not stuck.

Proof, in one simulated house around the real compiled SAT code: without the tolerance band the starts 3.0 and 5.0 both end at 0.80. When the pause and the burn at minimum power both count, 20 of 20 runs end between 0.68 and 0.80. With the room temperature rounded to 0.1 C the current code converges without a change.

Field check in the recorded telemetry: 20 of 1175 full hours lost more than 10 % of the ticks this way. Nine recorded units have the self-tune on; the coefficient moved at eight of them, the ninth has almost no data. No unit shows the problem. This is a small set of recordings with gaps, so it is no proof that the problem does not occur.

Advice, shared by Claude-architect after a second read: leave it for now, no question to Sergeant D. The cost is 0.1 C too warm. Reopen when a unit with the self-tune on loses most of its hours to min_mod and its coefficient does not move. A change then needs: gas boiler only, after TASK-3948, a replay of recordings first, and Robert, because it changes entry 174 (and 502 and 513). Correction: the rule in the simulation was wider than the rule in the first proposal; the proposed rule itself has not run.

Not verified: one model of a house, no hot water, no sun, no zones, no replay of a recording through the tuner, nothing on a unit. Report and scripts, local: OTGW-field-data/_comms/research-3961-selftune-steep_2026-12-30/report.md.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the cause is found and recorded in the notes (two mechanisms, both make hours drop out as min_mod), with a counter-proof in the simulation. Follow-ups: TASK-3965 (count these hours or not, only when a unit gets stuck) and TASK-3966 (a reason of its own for the pause of the tolerance band). Research only: no code changed, nothing built or benched for this task.
<!-- SECTION:FINAL_SUMMARY:END -->

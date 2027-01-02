---
id: TASK-2002
title: >-
  SAT: morning preheat, reach the next scheduled setpoint at its start time
  (Sergeant D proposal, 2.2.0)
status: To Do
assignee: []
created_date: '2026-11-16T12:54:00Z'
updated_date: '2027-01-02T20:46:17Z'
field_updated_at:
  content: '2027-01-02T20:46:17.013Z'
labels:
  - sat
  - feature
milestone: 2.2.0
dependencies: []
ordinal: 1024000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposed by Sergeant D for a release after 2.0.0, #dev-sat-mqtt https://discord.com/channels/812969634638725140/1105556725714649128/1571866919152128041 (2026-11-16 12:37 UTC): 'Morning Preheat. Since we will develop the weekly planner and SAT knows when the new setpoint change will occur we can develop the preheat feature. So let's say in the night the setpoint is 18.5, the day setpoint is 20 at 07:30 and the Morning preheat is enabled. SAT will start heating the home at about 5:10 so the home will be at 20 exactly at 7:30.' Depends on the weekly scheduler task. Related research: archived TASK-1566 (anticipation feasibility). Robert decides scope and priority.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design agreed with Sergeant D (how SAT estimates the start time, learning, limits) and recorded as entries
- [ ] #2 Robert's go recorded
- [ ] #3 Implementation with host tests red then green and a field or simulation proof that the room reaches the setpoint at the scheduled time
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Scope by Robert (2026-11-16 13:12 UTC, https://discord.com/channels/812969634638725140/1105556725714649128/1571875517676658750): 'That will be a 2.1.0 release or later.' Milestone 2.1.0 stays; needs-maintainer-ok stays until he gives the go.

2026-11-16 Robert released (DM 1571893376197074975, option A, relayed by the coordinator): planned for 2.1.0; design with Sergeant D after 2.0.0 stable. needs-maintainer-ok removed, milestone 2.1.0 kept.

Part of the feature-parity epic TASK-3514 (2026-12-17): this task closes a VTherm 13.0 / SAT 5.1.0 parity gap and counts toward re-scoring the comparison tables.

2027-01-02 21:45 local, Robert in the session (interactive), on the tasks around the weekly schedule: 'Zet alles in 2.2.0'. Milestone 2.1.0 -> 2.2.0 and the title follows: preheat needs the schedule of TASK-2001, which is 2.2.0. This replaces 'planned for 2.1.0' of 2026-11-16. The design with Sergeant D (AC1) is not started.
<!-- SECTION:NOTES:END -->

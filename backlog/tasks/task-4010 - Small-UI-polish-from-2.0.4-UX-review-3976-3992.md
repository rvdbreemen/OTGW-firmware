---
id: TASK-4010
title: Small UI polish from 2.0.4 UX review (3976/3992)
status: To Do
assignee:
  - '@claude-ux-designer'
created_date: '2026-12-31 19:32'
updated_date: '2026-12-31T21:50:00Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-ux-designer2 review 2026-12-31 19:24 (not blocking 2.0.4): deltaT shown at an overridden Flow; '35.00 %' next to '40%'; English names in the German override panel. Milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 At a glance, German, 375 px and 320 px, with the override badge shown: the status dot stays round and the badge moves to its own line when it does not fit next to the status text. Evidence: before and after screenshots.
- [ ] #2 The status line of At a glance is fixed as in AC2. The other points of the review have their own task: the percent format (TASK-4013), delta-T (TASK-4009) and the English names in the German override panel (TASK-4014).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fourth point (OMP-ux-designer, from OTGW-field-data/_comms/ux/task3992-panel-plaats-2026-12-31): At a glance at 375 px in German: next to the override badge the status text 'Kein Kessel verbunden' wraps and the status dot is squashed into an oval. Delta-T is calculated from the measured Flow and Return in three views: v2.js:4087 (System view), 4185 (At a glance), 4236 (Mission control), read at 338c5289f. The fix covers all three.

Scope split by OMP-Coordinator 2026-12-31: AC1 first asked for all three review points; delta-T (TASK-4009), the percent format (TASK-4013) and the English names (TASK-4014) are NOT fixed in this task. Delta-T is handled in TASK-4009 (label only, the calculation stays measured), not in this task.
<!-- SECTION:NOTES:END -->

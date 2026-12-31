---
id: TASK-4002
title: >-
  Update notice follow-ups: layout shift when the bar appears ~30 s after load;
  first-time users without an answer to 'Check for new versions?' never see the
  bar
status: To Do
assignee: []
created_date: '2026-12-31T09:54:00Z'
updated_date: '2026-12-31T10:12:00Z'
labels:
  - webui
  - ux
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 3913000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up ideas from the TASK-3999 UX review (2026-12-31, OMP-Coordinator), not in 2.0.3. (1) Layout shift because the update bar appears about 30 s after load. (2) First-time users who did not answer 'Check for new versions?' see only the old small chip and never the bar. Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Both points assessed and fixed or consciously accepted with Robert.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 10:12 Claude-webui: also role=status for screen readers on the update bar; and the bar appears ~30 s after load and shifts the page down. TASK-3999 test on e2f853639 not run yet (only same lines and node --check); diyless-power-cut-3709 22/22 green.
<!-- SECTION:NOTES:END -->

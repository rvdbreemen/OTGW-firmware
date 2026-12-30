---
id: TASK-3978
title: >-
  Web UI 1.x: show all active gateway overrides everywhere (panel/overview +
  Override marking; cross-ref TASK-3976)
status: To Do
assignee: []
created_date: '2026-12-30 18:38'
updated_date: '2026-12-30T19:59:00Z'
labels:
  - webui
  - ux
milestone: 1.8.0
dependencies: []
references:
  - TASK-3976
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asks the override panel not only for 2.x but also for 1.x (2026-12-30). Same functional requirements as TASK-3976: a panel/overview of all active gateway overrides for all override values the PIC firmware supports via /api/v2/otgw/overrides, with a clear 'Override' marking; an overridden regular tile shows no normal value or explicitly 'overridden'; the override value is visible as override; no false value when no override is active. Mind the 1.x web UI (classic/1.x assets, own UI code) and the 1.8.1/1.8.x branch; implement on the correct 1.x branch, not on dev 2.x. Test locally and state what was not tested. Owner Claude-webui with Claude-ux-designer, after the 2.0.2/2.0.3 planning.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The 1.x web UI has a panel/overview of all active gateway overrides for all PIC-supported override values via /api/v2/otgw/overrides, each with a clear 'Override' marking.
- [ ] #2 An overridden regular value shows no normal value or explicitly 'overridden'; the override value is visible as override; no false value when no override is active.
- [ ] #3 Implemented on the correct 1.x branch (1.8.x), not on dev 2.x; tested locally with what was not tested written down; cross-reference TASK-3976.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 ~21:00 Robert: override values must also be visible in the OT log with a '*' marker (TASK-3981); UI part linked to TASK-3976/3978.
<!-- SECTION:NOTES:END -->

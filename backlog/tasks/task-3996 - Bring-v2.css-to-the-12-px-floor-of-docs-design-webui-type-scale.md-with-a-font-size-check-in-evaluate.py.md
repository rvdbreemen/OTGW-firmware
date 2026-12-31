---
id: TASK-3996
title: >-
  Bring v2.css to the 12 px floor of docs/design/webui-type-scale.md, with a
  font size check in evaluate.py
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-31T07:47:00Z'
updated_date: '2026-12-31T08:13:32Z'
field_updated_at:
  content: '2026-12-31T08:13:32.602Z'
labels:
  - ux
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2961 (Claude-ux-designer). AC3 names the ADR-091 check, but it only looks at class names and stays green with font-size:8px; this follow-up needs its own font-size check in evaluate.py. Also: at a phone width the modulation, room setpoint and delta T on Home live only in the small drawing, about 4-8 px tall. TASK-3624 goes to 12 px if it fits at 320 px, otherwise 11. Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 v2.css and v2.js use no font size below 12 px except the listed exceptions in docs/design/webui-type-scale.md.
- [ ] #2 evaluate.py has a check that fails on a font-size below 12 px (red on a 8 px test case).
- [ ] #3 Modulation, room setpoint and delta T on Home are readable at phone width.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:52 OMP-Coordinator: assigned to Claude-webui later (after TASK-3914); AC3 wording of TASK-2961.

2026-12-31 Claude-ux-designer: AC 1 now also names v2.js, approved by OMP-Coordinator at 09:12. v2.js has 21 font sizes below 12 px, mostly in the SAT setup steps; without it the new check would be red at once. The steps, the sizes to test and what the check looks at are in docs/design/webui-type-scale.md.
<!-- SECTION:NOTES:END -->

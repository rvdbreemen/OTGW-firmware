---
id: TASK-3996
title: >-
  Bring v2.css to the 12 px floor of docs/design/webui-type-scale.md, with a
  font size check in evaluate.py
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-31 07:47'
updated_date: '2026-12-31T07:53:00Z'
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
- [ ] #1 v2.css uses no font size below 12 px except the listed exceptions in docs/design/webui-type-scale.md.
- [ ] #2 evaluate.py has a check that fails on a font-size below 12 px (red on a 8 px test case).
- [ ] #3 Modulation, room setpoint and delta T on Home are readable at phone width.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:52 OMP-Coordinator: assigned to Claude-webui later (after TASK-3914); AC3 wording of TASK-2961.
<!-- SECTION:NOTES:END -->

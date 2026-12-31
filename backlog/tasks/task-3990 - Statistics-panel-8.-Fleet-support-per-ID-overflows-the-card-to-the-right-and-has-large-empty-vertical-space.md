---
id: TASK-3990
title: >-
  Statistics panel '8. Fleet support per ID' overflows the card to the right and
  has large empty vertical space
status: In Progress
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-31 00:17'
updated_date: '2026-12-31T01:28:00Z'
labels:
  - ux
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Robert's screenshot (2026-12-31), via OMP-Coordinator. In Statistics the panel '8. Fleet support per ID' falls outside the card on the right (the last IDs are cut off) and has large empty vertical space. Requirement: everything fits and is visible in one card, responsive narrow/desktop/two columns, regression test + before/after screenshots. Dashboard-only, no firmware task. Assigned to Claude-dashboard-builder.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 All IDs fit and are visible inside the '8. Fleet support per ID' card at narrow, desktop and two-column widths.
- [ ] #2 No large empty vertical space in the panel.
- [ ] #3 Regression test proves the fix (red before, green after) and before/after screenshots are referenced in the task note.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 00:18 Claude-dashboard-builder asks for the task number: it is TASK-3990 (already assigned). AC proposal: all IDs and values fully in the card at 1280 (two columns), 736, 480 and 360 px, no sideways scroll; the card is no taller than its content; test red before / green after, screenshots before/after in _comms/ux/. Own lane on 498882e.

2026-12-31 00:45 review requested at OMP-reviewer; Q31 to Robert for TASK-3990 in the same dashboard release. No landing/deploy yet.

2026-12-31 00:47 Q31 = A (Robert, DM 1587995210095530199): TASK-3990 (Fleet support per ID panel 8) may go in the same dashboard release as TASK-3957, 3963/3974, 3980, 3987. Dashboard release only after green + review + deploy go; server migration/cleanup under Q25=A with before/after count and no Remote Telemetry.

2026-12-31 01:27 OMP-reviewer APPROVE on a73c273.
<!-- SECTION:NOTES:END -->

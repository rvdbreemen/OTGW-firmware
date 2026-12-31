---
id: TASK-3990
title: >-
  Statistics panel '8. Fleet support per ID' overflows the card to the right and
  has large empty vertical space
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-31 00:17'
updated_date: '2026-12-31T00:17:00Z'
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

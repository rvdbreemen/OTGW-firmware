---
id: TASK-3987
title: >-
  Dashboard Statistics '11. Processing' values are invisible at narrow width
  (td.num right-align + nowrap + long Schedule text; stats.js:112, style.css:97)
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-30 22:58'
updated_date: '2026-12-30T22:58:00Z'
labels:
  - bug
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Robert's screenshot (2026-12-30), via OMP-Coordinator. On narrow screens the Statistics '11. Processing' values are pushed out of view: td.num right-align with nowrap and a long Schedule text (stats.js:112, style.css:97). Dashboard-only, no firmware task. Claude-dashboard-builder fixes it on his own lane with a regression test and screenshots. Source references: stats.js:112, style.css:97.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The '11. Processing' values are visible at a narrow viewport width; regression test proves it goes red before and green after.
- [ ] #2 Screenshots before and after at narrow width are attached to the task.
<!-- AC:END -->

---
id: TASK-3395
title: 'Dashboard: show the skipped sample-time count per unit on the unit page'
status: To Do
assignee: []
created_date: '2026-12-10T22:41:50Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1327000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3353 made the dashboard job skip a sample time that is not a valid time instead of failing the whole run, and counts the skipped ones per unit over 30 days as skipped_t_30d in the aggregate; it is only in GET /api/units today (7 of 7 units carry the key, sum 0 on 2026-12-10; 0 hits in frontend/; recorded by dashboard-builder, not re-run). A unit that sends garbage sample times is therefore invisible on screen. Show the count on the unit (device) page. References: TASK-3353, dashboard docs/HANDOFF.md section 28.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The device page shows skipped_t_30d next to the unit's other 30 day health figures, hidden or neutral at 0, with a short text that says what it counts (sample times skipped because they were not a valid time, last 30 UTC day rows)
- [ ] #2 Browser test on synthetic aggregate data for 0 and for more than 0, red on the current page first, plus a mutant that drops the figure
- [ ] #3 docs/statistics-catalog.md and docs/api.md name where the figure is shown; synthetic screenshot before and after
- [ ] #4 No change to the API or to storage
<!-- AC:END -->

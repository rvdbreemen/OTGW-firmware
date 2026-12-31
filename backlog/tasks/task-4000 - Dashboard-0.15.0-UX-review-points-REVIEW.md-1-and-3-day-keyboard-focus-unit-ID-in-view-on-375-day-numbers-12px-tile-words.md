---
id: TASK-4000
title: >-
  Dashboard 0.15.0 UX review points (REVIEW.md 1 and 3): day keyboard focus,
  unit ID in view on 375, day numbers >=12px, tile words
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-31 09:21'
updated_date: '2026-12-31T11:07:00Z'
labels:
  - ux
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2026-12-31 (UX review of dashboard 0.15.0, REVIEW.md points 1 and 3). Next dashboard release, together with TASK-3457. Assigned to Claude-dashboard-builder. Light build now; Chrome in the same test slot as TASK-3457. AC4 waits on Q43 (words Robert chooses).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After choosing a day with the keyboard the focus stays on the chosen day.
- [ ] #2 At 375 wide the unit ID stays in view while scrolling horizontally in Units.
- [ ] #3 Day numbers >= 12 px and the hot-water marking >= 11 px without overflow.
- [ ] #4 Tile on Home and Statistics with the words Robert chooses (waits on Q43).
- [ ] #5 Test red on old / green on new + before/after images at 1280 and 375.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 09:26 Claude-dashboard-builder picked up the day-picker focus fix under this task (AC1): focus stays on the chosen day when it was in the day picker; the page does not grab focus on open; test red/green. Lane lane/claude-last-data (d621c13 plus fix). Column and small texts wait.

2026-12-31 10:16 Q43=A (Robert): tile words: '19 others share remote telemetry' / '17 registered before 2.0.2 and are not in the 4. Some of them can be in the 19.'

2026-12-31 11:06 AC4 is limited to the Home tile (Q43 was only about the Home tile); do not change the Statistics sentence without Robert. Next dashboard version = TASK-4000 (tegelwoorden Q43 + 3 UX points + VERSIONS.md) + TASK-3457; one ID each. Dashboard master pushed 7a683f7 (FF on 9dff48d). Chrome slot 45-60 min after Claude-dev's 216+34 and the 2.0.3 publication; deployment needs its own yes from Robert after review+tests.
<!-- SECTION:NOTES:END -->

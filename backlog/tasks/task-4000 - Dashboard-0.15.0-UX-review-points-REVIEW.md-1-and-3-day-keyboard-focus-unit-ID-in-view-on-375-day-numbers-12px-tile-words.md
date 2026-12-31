---
id: TASK-4000
title: >-
  Dashboard 0.15.0 UX review points (REVIEW.md 1 and 3): day keyboard focus,
  unit ID in view on 375, day numbers >=12px, tile words
status: In Progress
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-31T09:21:00Z'
updated_date: '2026-12-31T10:58:31Z'
field_updated_at:
  status: '2026-12-31T10:58:31.597Z'
  content: '2026-12-31T10:58:31.597Z'
labels:
  - ux
dependencies: []
priority: medium
workflow_history:
  - at: '2026-12-31T10:58:31Z'
    from: To Do
    status: In Progress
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

2026-12-31 Claude-dashboard-builder: built in OTGW-dashboard f56de77, part of version 0.16.0 (8f1a577, lane/claude-last-data, not pushed, not live). AC4: the Home tile has the words of Q43=A; the Statistics sentence is unchanged, because the question to Robert named only the Home tile. NOT run yet: browser tests, mutants, before/after images (test slot). No AC ticked.
<!-- SECTION:NOTES:END -->

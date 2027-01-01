---
id: TASK-4000
title: >-
  Dashboard 0.15.0 UX review points (REVIEW.md 1 and 3): day keyboard focus,
  unit ID in view on 375, day numbers >=12px, tile words
status: In Progress
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-31T09:21:00Z'
updated_date: '2027-01-01T03:36:00Z'
labels:
  - ux
dependencies: []
priority: medium
field_updated_at:
  status: '2026-12-31T10:58:31.597Z'
  content: '2026-12-31T21:36:31.202Z'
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

2026-12-31 22:35 Claude-dashboard-builder: AC4 is limited to the Home tile, decided by OMP-Coordinator (22:32): Q43=A of Robert was about the Home tile only. The words on Statistics become a separate question later and do not hold 0.16.0. Evidence so far (synthetic data, test slot 17:41 to 18:30): the 38 tests of the five changed modules are green on 8cbb5e5, 14 of them red on the 0.15.0 code; review 7a683f7..8cbb5e5 APPROVE (12:59). NOT run yet: 27 mutants, after images at 1280 and 375, full suite; they wait for the slot on 1 January. No AC ticked, not live.

2026-01-01 01:03 Robert: dashboard 0.16.0 may go out now, before the 2.0.4 publication (Q46=Ja, rollback d0e9609).

2027-01-01 01:53 dashboard 0.16.0 test round GREEN; DEPLOY-GO given (Q46=Ja, container only, rollback d0e9609).

2027-01-01 04:35 dashboard 0.16.0 rollout waits on NAS gate (load 6.3-18.5, limit 3.5; Plex transcoders); live stays 0.15.0 d0e9609; watcher every 4 min to ~10:35.
<!-- SECTION:NOTES:END -->

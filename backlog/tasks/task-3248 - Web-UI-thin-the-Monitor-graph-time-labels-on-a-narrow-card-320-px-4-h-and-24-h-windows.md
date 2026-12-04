---
id: TASK-3248
title: >-
  Web UI: thin the Monitor graph time labels on a narrow card (320 px, 4 h and
  24 h windows)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-04 01:25'
updated_date: '2026-12-04 01:34'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1242000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ux note on TASK-3125: at 320 px (card 266 px) the 4 h and 24 h windows draw 8 time labels and 7 pairs overlap (measured with getBBox on origin/dev 5eb63dd5f). graphTimeTicks takes the maximum tick count from the card width (GTICK_SP, viewBox units, set by the phone layout).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Test graph-tick-labels-phone: no two time labels overlap at 320 and 375 px for the 1 h, 4 h and 24 h windows; red on origin/dev (320 px 4 h and 24 h), green on the fix
- [x] #2 Desktop (1400 px) keeps 4..8 ticks; graph-time-axis-and-png-export and graph-phone-layout-3125 stay green
- [ ] #3 Gates green: v2-undefined-names, v2-nested-helper-scope, evaluate --quick; bench-tester phone-width look at 320 px on a unit
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 02:40 webui: fix in lane lane/ba-ticks (local, no build, no push per coordinator). graphTimeTicks now caps ticks by card width: GTICK_SP = ceil(3.8 x text units) set in graphApplyLayout, maxN = min(8, floor(plot width / GTICK_SP)); desktop unchanged (0 = at most 8). Evidence: tests/webui/graph-tick-labels-phone.test.mjs 7 tests; on origin/dev code 5 pass 2 FAIL (320 px, 4 h and 24 h: 7 overlapping pairs each, same as the getBBox measurement of docs/evidence/2026-12-03_webui-3125/capture.mjs); on the fix 7/7. graph-time-axis-and-png-export 11/11, graph-phone-layout-3125 8/8, v2-nested-helper-scope 2/2, v2-undefined-names 2/2, evaluate --quick 0 FAIL. Not verified: bench look on a real phone width, screenshots; AC3 open until the bench run.
<!-- SECTION:NOTES:END -->

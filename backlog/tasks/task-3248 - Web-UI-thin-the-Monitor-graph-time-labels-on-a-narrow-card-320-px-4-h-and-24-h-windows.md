---
id: TASK-3248
title: >-
  Web UI: thin the Monitor graph time labels on a narrow card (320 px, 4 h and
  24 h windows)
status: Done
assignee:
  - '@claude'
created_date: 2026-12-04 01:25
updated_date: '2026-12-05T06:24:00Z'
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
- [x] #3 Gates green: v2-undefined-names, v2-nested-helper-scope, evaluate --quick; bench-tester phone-width look at 320 px on a unit
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 02:40 webui: fix in lane lane/ba-ticks (local, no build, no push per coordinator). graphTimeTicks now caps ticks by card width: GTICK_SP = ceil(3.8 x text units) set in graphApplyLayout, maxN = min(8, floor(plot width / GTICK_SP)); desktop unchanged (0 = at most 8). Evidence: tests/webui/graph-tick-labels-phone.test.mjs 7 tests; on origin/dev code 5 pass 2 FAIL (320 px, 4 h and 24 h: 7 overlapping pairs each, same as the getBBox measurement of docs/evidence/2026-12-03_webui-3125/capture.mjs); on the fix 7/7. graph-time-axis-and-png-export 11/11, graph-phone-layout-3125 8/8, v2-nested-helper-scope 2/2, v2-undefined-names 2/2, evaluate --quick 0 FAIL. Not verified: bench look on a real phone width, screenshots; AC3 open until the bench run.

2026-12-04 03:10 webui: bench beta.535+5147bd3 on .76 (bench-tester, ledger _builds/2.0.0-beta.535.md): 320 px 4 h 7 labels/6 overlapping pairs before vs 3/0 after, 24 h 7/6 vs 4/0, 1 h 3 labels, 375 px and desktop 0 overlaps, no console exceptions, no horizontal scroll. Open point he reported: desktop 4 h 8 labels (run 02:45) vs 7 (run 02:57). Closed on the host: tests/webui/graph-tick-desktop-unchanged.test.mjs calls the OLD graphTimeTicks (origin/dev 5eb63dd5f via git show) and the NEW one with the same fixed now (02:45, 02:57, 03:00, 12:07, 23:59, 00:00 of one day) for 10 min, 1 h, 4 h, 6 h, 24 h in Europe/Amsterdam and Asia/Kolkata: output deepEqual identical, 2/2 green; so the 8 to 7 is time drift (window start 22:45 vs 22:57), not a regression. Same file on a 266 px card (320 px viewport): old/new label counts 10 min 5/5, 1 h 6/6, 4 h 8/4, 6 h 6/6, 24 h 7/4. Mutant (desktop cap 8 changed to 7) turns the two desktop tests red. Not verified: a real phone width on a device (AC3 stays open).

2026-12-05 otgw-docs bookkeeping sweep (coordinator order 07:21): AC3 ticked on existing evidence. Gates: v2-undefined-names 2/2, v2-nested-helper-scope 2/2, evaluate --quick 0 FAIL (note 2026-12-04 02:40). Bench-tester look at 320 px on a unit: ledger OTGW-field-data/_builds/2.0.0-beta.535.md line 2026-12-04 03:00 (TASK-3248, .76, githash 5147bd3: 320 px 4 h 3 labels and 24 h 4 labels, 0 overlaps, no horizontal scroll). Caveat kept: Chrome emulation of 320 px, not a real phone; the AC says 'on a unit', which this meets.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Graph time labels no longer touch on a narrow card: graphTimeTicks caps the tick count by card width (GTICK_SP set by the phone layout), desktop unchanged. AC1: tests/webui/graph-tick-labels-phone.test.mjs 7/7, old code 5 pass 2 fail (320 px 4 h and 24 h). AC2: graph-tick-desktop-unchanged 3/3 (mutant red), graph-time-axis-and-png-export 11/11, graph-phone-layout-3125 8/8. AC3: v2-nested-helper-scope 2/2, v2-undefined-names 2/2, evaluate --quick 0 FAIL; bench .76 beta.535+5147bd3 ledger line 2026-12-04 03:00: 320 px 0 overlaps, 375 px and desktop clean. Not verified: a real phone (Chrome emulation only), Safari and Firefox, real device history (stub data).
<!-- SECTION:FINAL_SUMMARY:END -->

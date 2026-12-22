---
id: TASK-3488
title: 'Web UI: print the msgID on every cell of the Monitor > OT support grid'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T21:13:19Z'
updated_date: '2026-12-21T13:00:53Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1380000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (2026-12-16, screenshot of Monitor > OT support): the msgID should be printed on all cells, always, so the numbers can be read off. Today renderSupport() (v2.js:3080) already writes the id into every cell, but .mcellq (v2.css:403-404) sets color:transparent; only :hover and .sel show it. Fix: always visible id, with a colour that has enough contrast on each cell state.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The msgID is visible on every cell, with readable contrast on each state: both, thermostat only, boiler only, not supported, never seen
- [x] #2 The number fits for three-digit ids at 375 px and is not clipped; hover and pinned outlines are kept
- [x] #3 Red-then-green page test: red on the old v2.css, green on the fix
- [x] #4 Screenshots before and after with the synthetic grid only
- [x] #5 Bench on .76 through the bench-tester in the LittleFS-only candidate batch with TASK-3484
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
CSS only in v2.css (.mcellq): the id colour is no longer transparent. Per state colour from existing tokens: both and boiler only and not supported use --on-fill, thermostat only uses --on-accent, never seen uses --text; hover and pinned keep their outlines and no longer need to switch the colour; at 480 px and below the font drops to .5rem with a small negative letter-spacing and overflow is hidden so a clipped id would show in the test. Test tests/webui/ot-support-cell-ids-3488.test.mjs: S1 contrast 4.5:1 per state in light and dark theme, S2 all 128 ids shown and not clipped at 375 px, S3 the pinned cell keeps its 3 px ring. Red run on a copy of data/ from abcfb3783 (old v2.css, transparent id). If a state misses 4.5:1 the colour for that state is changed until it passes. Screenshots with the synthetic support map only, desktop and 375 px, light and dark. Bench on .76 rides the LittleFS candidate with TASK-3484.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-17, committed 516a35fe0. Test tests/webui/ot-support-cell-ids-3488.test.mjs: green on the fix tree rc=0 4 of 4 (S1 contrast at least 4.5 on every state in light and dark, S2 375 px every id fits, S3 pinned ring kept); red on the old data/ (copy from abcfb3783) rc=1, 2 pass 2 fail: S1 light and dark fail because the id colour is transparent rgba(0, 0, 0, 0); S2 and S3 pass on old too, they guard fit and ring.

Screenshots with the synthetic grid: shots-2026-12-17/3488-support-375-before.png and 3488-support-375-after.png (375 px, ids visible on every cell, thermostat-only cells in accent colour). Bench AC5 rides the C1 candidate on .76.

Code landed 41bd5aa33 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Code landed 41bd5aa33 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: 41bd5aa33 is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: tests/webui/ot-support-cell-ids-3488.test.mjs, 4 of 4 green on the fix, red on the old v2.css (task notes; noted at the lane sha 516a35fe0, whose v2.css and test hunks are byte-identical to 41bd5aa33). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #5 Bench on .76 through the bench-tester in the LittleFS-only candidate batch with TASK-3484. Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

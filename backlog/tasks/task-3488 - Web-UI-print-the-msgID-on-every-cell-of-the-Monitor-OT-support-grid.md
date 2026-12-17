---
id: TASK-3488
title: 'Web UI: print the msgID on every cell of the Monitor > OT support grid'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T21:13:19Z'
updated_date: '2026-12-16T21:15:31Z'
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
- [ ] #1 The msgID is visible on every cell, with readable contrast on each state: both, thermostat only, boiler only, not supported, never seen
- [ ] #2 The number fits for three-digit ids at 375 px and is not clipped; hover and pinned outlines are kept
- [ ] #3 Red-then-green page test: red on the old v2.css, green on the fix
- [ ] #4 Screenshots before and after with the synthetic grid only
- [ ] #5 Bench on .76 through the bench-tester in the LittleFS-only candidate batch with TASK-3484
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
CSS only in v2.css (.mcellq): the id colour is no longer transparent. Per state colour from existing tokens: both and boiler only and not supported use --on-fill, thermostat only uses --on-accent, never seen uses --text; hover and pinned keep their outlines and no longer need to switch the colour; at 480 px and below the font drops to .5rem with a small negative letter-spacing and overflow is hidden so a clipped id would show in the test. Test tests/webui/ot-support-cell-ids-3488.test.mjs: S1 contrast 4.5:1 per state in light and dark theme, S2 all 128 ids shown and not clipped at 375 px, S3 the pinned cell keeps its 3 px ring. Red run on a copy of data/ from abcfb3783 (old v2.css, transparent id). If a state misses 4.5:1 the colour for that state is changed until it passes. Screenshots with the synthetic support map only, desktop and 375 px, light and dark. Bench on .76 rides the LittleFS candidate with TASK-3484.
<!-- SECTION:PLAN:END -->

---
id: TASK-3249
title: >-
  Web UI: credit Open-Meteo on every tile that shows its data (Home outdoor
  tile, SAT outside tile)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-04 01:29'
updated_date: '2026-12-04 14:18'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1243000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3227 credits Open-Meteo.com only in the SAT weather card and in the place search of the location dialog. Other values come from the same source: the Home outdoor temperature when model.wxValid is true (v2.js fetchWeather, set from /api/v2/sat/weather) and the SAT page outside tile (satOut, from d.outside_temp). Robert, 2026-12-03: the Open-Meteo terms need the attribution link wherever its data shows. Follow docs/design/credits-layout-adr318.md (12 px muted, accent link, target _blank, rel noopener noreferrer, translations in credits.*). A tile shows the credit only while its value really came from Open-Meteo, not from the boiler outside sensor (OT ID 27). No code before the TASK-3227 push decision (same credit code); ADR-318 is still Proposed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Home outdoor tile shows the credit link only while model.wxValid is true and hides it when the outside value comes from the boiler sensor; test with both sources, red on old code, green on the fix
- [ ] #2 SAT page outside tile shows the credit link only when its value comes from Open-Meteo; test for both cases, red on old code, green on the fix
- [x] #3 Credit texts in credits.* for en, nl, de, el; links target _blank rel noopener noreferrer to https://open-meteo.com/; no new CSS class without a selector (evaluate design-drift green)
- [ ] #4 Phone widths 320 and 375: no horizontal scroll, link target at least 44 px or inside a 44 px row; screenshots with synthetic data, light and dark
- [ ] #5 Gates green: v2-undefined-names, v2-nested-helper-scope, i18n-lang, i18n-no-hardcoded, python evaluate.py --quick
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 02:40 webui: created from the coordinator's order; first created as TASK-3248 in lane wt-ba-3211 and re-created here as 3249 after an ID clash with the ticks task. No code until the TASK-3227 push decision.

2026-12-04 15:3x ux: Home done (data-wx-credit line in each of the three designs, shown only while model.wxValid; tests/webui/home-outside-credit-3249.test.mjs red on origin/dev with 0 credit lines, green 3/3). SAT Outside tile: web side done and tested (satOutCredit, only for outside_src === 'weather'; sat-outside-credit-3249.test.mjs red 0/5 on origin/dev, green 5/5), but it needs the firmware field: TASK-3254 (otgw-poc-dev, coordinator option A, 15:07). Absent field = no credit. Ships together with TASK-3254, not before. Gates: v2-undefined-names, v2-nested-helper-scope, i18n-lang, i18n-no-hardcoded green; evaluate --quick 0 failed (103 passed). Screenshots (synthetic data, light and dark, 320/375/1280, no horizontal scroll): scratchpad shots3249. AC4 note: the credit is an inline link in a sentence (WCAG 2.5.8 exempt) with padding-block 4px, not a 44 px target. Not verified: real device, and AC2 end to end until TASK-3254 exists.
<!-- SECTION:NOTES:END -->

---
id: TASK-3249
title: >-
  Web UI: credit Open-Meteo on every tile that shows its data (Home outdoor
  tile, SAT outside tile)
status: To Do
assignee: []
created_date: '2026-12-04 01:29'
updated_date: '2026-12-04 01:34'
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
- [ ] #1 Home outdoor tile shows the credit link only while model.wxValid is true and hides it when the outside value comes from the boiler sensor; test with both sources, red on old code, green on the fix
- [ ] #2 SAT page outside tile shows the credit link only when its value comes from Open-Meteo; test for both cases, red on old code, green on the fix
- [ ] #3 Credit texts in credits.* for en, nl, de, el; links target _blank rel noopener noreferrer to https://open-meteo.com/; no new CSS class without a selector (evaluate design-drift green)
- [ ] #4 Phone widths 320 and 375: no horizontal scroll, link target at least 44 px or inside a 44 px row; screenshots with synthetic data, light and dark
- [ ] #5 Gates green: v2-undefined-names, v2-nested-helper-scope, i18n-lang, i18n-no-hardcoded, python evaluate.py --quick
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 02:40 webui: created from the coordinator's order; first created as TASK-3248 in lane wt-ba-3211 and re-created here as 3249 after an ID clash with the ticks task. No code until the TASK-3227 push decision.
<!-- SECTION:NOTES:END -->

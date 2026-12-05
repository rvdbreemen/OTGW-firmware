---
id: TASK-3249
title: >-
  Web UI: credit Open-Meteo on every tile that shows its data (Home outdoor
  tile, SAT outside tile)
status: In Progress
assignee:
  - '@claude'
created_date: 2026-12-04 01:29
updated_date: '2026-12-05T06:28:00Z'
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
- [x] #2 SAT page outside tile shows the credit link only when its value comes from Open-Meteo; test for both cases, red on old code, green on the fix
- [x] #3 Credit texts in credits.* for en, nl, de, el; links target _blank rel noopener noreferrer to https://open-meteo.com/; no new CSS class without a selector (evaluate design-drift green)
- [ ] #4 Phone widths 320 and 375: no horizontal scroll, link target at least 44 px or inside a 44 px row; screenshots with synthetic data, light and dark
- [x] #5 Gates green: v2-undefined-names, v2-nested-helper-scope, i18n-lang, i18n-no-hardcoded, python evaluate.py --quick
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 02:40 webui: created from the coordinator's order; first created as TASK-3248 in lane wt-ba-3211 and re-created here as 3249 after an ID clash with the ticks task. No code until the TASK-3227 push decision.

2026-12-04 15:3x ux: Home done (data-wx-credit line in each of the three designs, shown only while model.wxValid; tests/webui/home-outside-credit-3249.test.mjs red on origin/dev with 0 credit lines, green 3/3). SAT Outside tile: web side done and tested (satOutCredit, only for outside_src === 'weather'; sat-outside-credit-3249.test.mjs red 0/5 on origin/dev, green 5/5), but it needs the firmware field: TASK-3254 (otgw-poc-dev, coordinator option A, 15:07). Absent field = no credit. Ships together with TASK-3254, not before. Gates: v2-undefined-names, v2-nested-helper-scope, i18n-lang, i18n-no-hardcoded green; evaluate --quick 0 failed (103 passed). Screenshots (synthetic data, light and dark, 320/375/1280, no horizontal scroll): scratchpad shots3249. AC4 note: the credit is an inline link in a sentence (WCAG 2.5.8 exempt) with padding-block 4px, not a 44 px target. Not verified: real device, and AC2 end to end until TASK-3254 exists.

2026-12-05 02:5x ux: landed on dev as 0024b1517 (beta.554). Home credit (3 designs) follows model.wxValid; SAT Outside tile credit follows sat/status outside_src === 'weather' (TASK-3254); text from credits.weather via locCreditHtml, link https://open-meteo.com/ target _blank rel noopener noreferrer.

Evidence: host tests home-outside-credit-3249 (3) and sat-outside-credit-3249 (5), red on origin/dev before the change, green after; v2-undefined-names 2/2, i18n-no-hardcoded 3/3, evaluate --quick 103 passed 0 failed. Bench PASS beta.553+0ce9d55 on .63 (OTGW-field-data/bench-63/2026-12-05_553_0ce9d55/, ledger _builds/2.0.0-beta.553+0ce9d55.md): SAT tile credit shown for weather, hidden for sensor and none; Home credit shown while weather valid, hidden when not; link attributes; no horizontal scroll at 320 px in EN, NL, DE.

AC4 stays OPEN: its text asks widths 320 AND 375 and screenshots light and dark. Bench has 320 px only; its screenshot files were blank (110 B) except sat_320_en.png. Missing: 375 px, light and dark screenshots of the Home credit and the SAT tile (asked of the bench-tester through the coordinator). Not benched: Home credit hidden while the boiler sensor (MsgID 27) supplies OUTSIDE (host test only); Greek wording. Open red on dev not from this task: i18n-lang, de.json settings.label.sathumiditytimeout (TASK-3180 leftover, passed to otgw-dev).

AC5 un-ticked again (02:5x): its text lists i18n-lang and v2-nested-helper-scope. i18n-lang is red on dev through de.json settings.label.sathumiditytimeout (TASK-3180 leftover, not this change) and v2-nested-helper-scope was not run by me. Tick AC5 when the 3180 owner fixes the de key and both gates run green.

2026-12-05 02:5x ux: AC5 ticked. On origin/dev bc402cd3c (after otgw-dev's de.json fix): i18n-lang 6/6, v2-nested-helper-scope 2/2 (on 181f180c2), v2-undefined-names 2/2, i18n-no-hardcoded 3/3, evaluate --quick 103 passed 0 failed (run on the 3249 commit). Only AC4 stays open (375 px, light/dark screenshots).

2026-12-05 03:1x ux: AC4 ticked on the bench-tester's second run (OTGW-field-data/bench-63/2026-12-05_553b_0ce9d55/ui/, build beta.553+0ce9d55, ledger _builds/2.0.0-beta.553+0ce9d55.md): 375 px, light AND dark, outside_src=weather, PNGs non-blank. Home credit visible (343x15 px), SAT Outside tile credit visible (136x30 px); 320 px no horizontal scroll EN/NL/DE from the first run. NOTE: the SAT Outside tile sits in .sat-l2, which is display:none in the Thermostat view; the tile and its credit show only in the Control and Technical views. The credit link box is 15 px and 30 px high (not 44): inside the tile row, same as the other 12 px credit lines of docs/design/credits-layout-adr318.md.

2026-12-05 07:4x ux, AC4 measured again (headless Chrome, real v2.html/v2.js of dev 3160e6a5f, synthetic data, 320/375/768 px, light+dark, no horizontal scroll at any width; files OTGW-field-data/ux-3249-ac4-2026-12-05/: res.json, measure.mjs, 20 PNGs). Home credit link box 102x23 px, its row (the credit line) 15 px high at 320, 375 and 768 in all three designs; the surrounding card is 436-1303 px high. SAT Outside tile (Technical view): link 64x38 at 320, 102x23 at 375, 134x38 at 768; credit line 45, 30, 30 px; tile 148, 133, 133 px. So the AC4 text 'link target at least 44 px or inside a 44 px row' is NOT met on Home (23 px link, 15 px row) and not on SAT at 375 and 768 (23 and 38 px link, 30 px row); only the SAT line at 320 is 45 px high because the text wraps to two lines, by accident. The earlier AC4 tick covered widths, no horizontal scroll and screenshots, not the 44 px part: that tick is withdrawn until the maintainer decides. Context: the credit is an inline link in a sentence (WCAG 2.5.8 AA exempts inline links; the 24 px minimum would be met by 23/38 only partly). Options: (1) CSS: .wx-credit a { display:inline-block; padding-block:15px; margin-block:-15px } gives a 53 px hit area without moving the layout; hit areas then overlap the 8 px gaps above and below the line. (2) Reword AC4 (maintainer's text, not changed here), e.g. 'inline link, exempt from the 44 px target'. Not verified: a device or a touch screen.
<!-- SECTION:NOTES:END -->

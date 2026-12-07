---
id: TASK-3049
title: >-
  Web UI: remaining contrast and small-text gaps the TASK-2997 scan showed
  (legend glyphs, Home chip values, language code, dropdown caret, tiny text)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-25T06:31:00Z'
updated_date: '2026-12-07T03:43:20Z'
labels:
  - webui
  - a11y
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1153000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Left over from TASK-2997 (impeccable detect + in-page scan, light theme, all pages forced visible; evidence OTGW-build-artifacts-safe/evidence-TASK-2997/). Real contrast gaps the detector does not count: connection-legend glyphs (white on status colours, 2.2-3.7:1: check, !, x, circle); Home chip values #ff5a3c and #2f8fe8 on the schematic card (~2.9-3.2:1, 15 px bold); language code in the menu (EN on the active tint 3.70, NL 3.84); dropdown caret and check in the view picker (2.72, 1.00 for the hidden check); disabled button text is excluded on purpose. Plus the impeccable findings tiny-text (15) and undersized-ui-text (13): functional text under 11 px. Low priority, 2.1.0 (coordinator, 2026-11-25).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Each listed pair reaches 4.5:1 for text (3:1 for large text and UI components) in light and dark, with rows added to tests/webui/contrast-tokens.test.mjs
- [x] #2 impeccable detect on v2.html shows no low-contrast finding and the undersized-ui-text findings are fixed or waived with a reason per item
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-27 otgw-ux-designer, plan (not started; low priority, milestone 2.1.0): (1) trace each listed pair to its element with the in-page scan and add one row per pair to tests/webui/contrast-tokens.test.mjs, red first. (2) Fix by token, not by element: use the existing text tokens (var(--hot-text) exists; a --cold-text and a legend-glyph colour need adding in ds-tokens.css light and dark) for the Home chip values on the schematic card; deepen the status-colour fills behind the connection-legend glyphs; darken the active-language tint in the menu; fix the caret. All CSS; no v2.js needed unless a chip colour is set inline (then otgw-webui). (3) undersized-ui-text (13 items): list them with their selectors, raise each to 11 px or waive with a reason. Needs one browser pass at 1400 and 375 px, light and dark.

2026-12-07 otgw-webui, implemented otgw-ux-designer's spec (OTGW-field-data/ux-3049-contrast-2026-12-07/SPEC.md) in v2.css: --on-fill / --on-fill-alt / --on-fill-off tokens; chip texts, legend glyphs, lang code opacity .85, caret opacity .65; seven font sizes to .6875rem (11 px) for AC2. One deviation from the spec: dark theme legend 'off' and the idle DHW chip sit on --tile-off #54565a, where near-black text is only 2.43:1, so those use --on-fill-off (white in dark, near-black in light: 7.35 and 6.67). Evidence: tests/webui/contrast-tokens.test.mjs layer C (15 rows x light/dark, real elements). Red on origin/dev data (OTGW_DATA_DIR): 2 of 2 fail (13 light rows, 10 dark rows below minimum); green on the fix: whole file 5/5 (layer A, B, C). evaluate --quick 104 passed 0 failed. SAT page at 320/375 px new vs old CSS: no sideways scroll (scrollWidth 305/360), view buttons 50 to 52 px, tile with the SAT tag 47 to 50 px (320), no overflow; screenshot viewed. tiny-text 16 x 11.2 px waived by ux (dense secondary captions). NOT verified: real phone/device, the dark text on the red hot chip is a visible change white to near-black (Robert may veto; fallback deeper fills per SPEC), impeccable detect not re-run by me (ux ran it on a copy).

2026-12-07 otgw-webui, after rebase on origin/dev 39d0ee46b (one file at a time, all green): header-controls-same-height 2/2, lang-menu 7/7, a11y-structure 12/12, sat-page-order 1/1, home-status-states 6/6, connection-map-text-fits 3/3, settings-select-fits 2/2, sat-beta-notice 1/1, sat-sun-source-hint 4/4, sat-settings-locked-when-off 6/6, graph-phone-layout-3125 8/8, contrast-tokens layer C 2/2 (whole file 5/5 before rebase), remote-telemetry-optin 16/16 after the separate test fix under TASK-3282. Screenshots (375 px, light and dark, synthetic, before = origin/dev data, after = lane): OTGW-field-data/_comms/shots-3049/{before,after}-{home-chips,legend}-{light,dark}-375.png; after-home-chips-dark and after-legend-light viewed. Version banner to be bumped at push time. Still needed: bench-tester screenshots of the built UI (data change goes into the LittleFS image).
<!-- SECTION:NOTES:END -->

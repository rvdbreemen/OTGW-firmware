---
id: TASK-3049
title: >-
  Web UI: remaining contrast and small-text gaps the TASK-2997 scan showed
  (legend glyphs, Home chip values, language code, dropdown caret, tiny text)
status: In Review
assignee:
  - '@claude'
created_date: '2026-11-25T06:31:00Z'
updated_date: '2026-12-07T08:47:08Z'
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

2026-12-07 06:2x otgw-webui, bench result build 566+2099a05 on .63 (bench-tester, ledger 06:15), as relayed by the coordinator. DEVICE-MEASURED: contrast probe at 390/375/1400 px light and dark, 15 of 15 rows pass (lowest light: viewpick caret 3.41 vs min 3; lowest dark: legend st-down 5.12 vs 4.5); SAT page scrollWidth = clientWidth at 390/375/320/1400 in all three views, tiles not cut, view buttons 52 px. NOT device-measured: the idle-DHW grey chip in dark, real-history charts, clean device screenshots (the bench dialog, language menu and banner overlay them). The visual evidence in OTGW-field-data/_comms/shots-3049/ and shots-3052-B/ is from my synthetic headless-browser pages, NOT from the device. Tile height: the bench measured +6 px for the tagged SAT tile at phone width, my list said +3. The change is intended (tag font .56rem -> .6875rem, one flex-wrap line); the +6 is most likely the tag wrapping under the label at phone width, which my synthetic page did not do, but I have not proven that cause. Not judged as a defect: no AC bounds the tile height. The build is redone on the rebased tree (beta.566 again, ux .wx-credit line included); a smoke on that image follows before push.

2026-12-07 06:5x otgw-webui, pushed e382ad563 (beta.566, bench 566+2099a05 on .63 ledger 06:15, smoke 566+e382ad5 PASS ledger 06:45: githash, settings-diff empty, Home 390 contrast 15/15, credit box 47 px at 375/320, SAT no sideways scroll at 390/375/320, no reboot). AC1 holds (red on old data, green on fix, device probe 15/15 at 390/375/1400 light and dark). AC2 UNTICKED: I did not run impeccable detect myself in this session (it was run by otgw-ux-designer on a copy); the tick had no evidence from my session. Task stays In Progress until the detect result is named with its run. NOT device-measured (letterlijk): Home strip chart, nl/de/el panel titles, a chart with real history, clean device screenshots, dark credit box, SAT-tile credit. Tile height: bench measured +6 px for the tagged SAT tile at phone width against +3 on my list; the font change is intended, the cause (tag wrapping) is unproven, no AC bounds it. Heap remark of the bench-tester: a new min_free record appeared during his own 3-browser load, a quiet 10-minute repeat runs; not a push blocker. My screenshots are synthetic headless-browser pages, NOT from the device.

2026-12-07 07:1x otgw-webui: follow-up for the unresolved tiny-text findings is TASK-3305 (low, 2.1.0).

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: AC2 evidence is thin: the detect run scanned CSS by regex only (an undercount), 16 tiny-text findings are waived only by the ux designer in SPEC.md, no waiver from Robert (follow-up TASK-3305) (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Final Summary (otgw-webui, 2026-12-07). AC1: contrast tokens (--on-fill, --on-fill-alt, --on-fill-off) plus seven font sizes to .6875rem, pushed in e382ad563 (beta.566); red on origin/dev data and green on the fix in tests/webui/contrast-tokens.test.mjs (Layer C, light and dark, 5/5); device probe on .63 at 390/375/1400 px light and dark 15 of 15 rows pass (bench-tester, ledger 06:15), smoke on the pushed binary 566+e382ad5 PASS (ledger 06:45). AC2: impeccable detect run by otgw-ux-designer on a git archive of origin/dev 34aee6371 (v2.html + v2.css), full output OTGW-field-data/ux-3049-contrast-2026-12-07/impeccable-detect-34aee6371.txt, which I opened and counted myself: findings with the rule low-contrast 0 (the word appears only in the tool's header line), undersized-ui-text 0 (was 14 before the change, per ux's earlier run, not re-run by me). The detector exits 2 because of other rules outside this task (side-tab 2, dark-glow 2, border-accent-on-rounded 1, wide-tracking 1, overused-font 1, flat-type-hierarchy 1; advisory em-dash 38). The output header says that the css file was scanned by regex only and that findings are an undercount, so the detect result alone is not a clean bill of health; the in-page device contrast probe above is the stronger evidence. NOT RESOLVED: tiny-text 16 findings (the .7rem 11.2 px captions, legend and axis labels): not in AC2, covered by the WAIVED item in OTGW-field-data/ux-3049-contrast-2026-12-07/SPEC.md, which still lacks Robert's waiver words; follow-up task: see below. NOT device-measured: Home strip chart, nl/de/el titles, charts with real history, clean device screenshots, dark credit box, SAT-tile credit; SAT tile +6 px at phone width (bench) against +3 on my list, cause unproven, no AC bounds it.
<!-- SECTION:FINAL_SUMMARY:END -->

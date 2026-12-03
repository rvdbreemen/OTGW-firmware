---
id: TASK-3125
title: 'Web UI: phone chart text too small (SVG viewBox scaling)'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-27T13:37:00Z'
updated_date: '2026-12-03T18:11:00Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
ordinal: 1034000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a 375 px phone the Monitor graph SVG (viewBox about 780 units wide) scales to about 0.48, so all chart text (y-axis labels, panel names) renders near 5 px and is unreadable. Seen in the TASK-3052 evidence screenshots (ux review 2026-11-27). Design item: a phone breakpoint with larger text in viewBox units or a narrower viewBox; not a TASK-3052 regression.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 At 375 px chart labels render at 10 px or more on screen
- [x] #2 No overlap of labels with plotted data at 375 px and 1400 px; screenshots before and after
- [x] #3 One-file web UI test for the chosen rule
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 16:40 otgw-webui PLAN (coordinator 16:55). Cause: #gstrip is one fixed viewBox of 780 units; at 375 px the card is about 340 px, scale about 0.44, so the 10-unit axis text is about 4.4 px on screen. Rule chosen: a phone layout, switched by the card width (under 560 px), that keeps the 780 viewBox and enlarges text in viewBox units to 23 (about 10 px on screen at scale 0.44) with room made for it: left margin C_X0 34 to 64, lane panels h 18 to 34, panel gaps 14 to 34 (titles above the panel), fewer time labels. The desktop layout stays byte-identical (static markup in v2.html kept). Implementation: the layout variables (C_X0, GPANEL, GPLOT_*, GLANE_Y, viewBox height) become one function graphLayout(phone) applied before renderGraph; the static frame is rebuilt from it in phone mode only. Not done: the SAT control-loop chart (drawPanelChart) is a separate chart; checked after, same fix only if it shares the problem. Tests: one-file webui test with the pure layout rule (label font on screen >= 10 px at 375, desktop unchanged); screenshots at 375 and 1400 with synthetic data before and after. Conflicts: ux-designer's 3 held lanes touch v2.js/css and land first; I rebase onto them before the push. Milestone is 2.1.0 in the task; the coordinator assigned it for today, so I follow that.

2026-12-03 18:20 otgw-webui, ux critique (18:06/18:09) applied: the rule is the card width, not a media query. Phone layout for a card under 700 px (landscape 667 included); text units = clamp(10.5 x 780 / cardWidth, 12, 32), margin 84, lanes 52, gaps 32, time-label offset 38, all times units/25, --gfs CSS var on #gstrip, recomputed on resize (150 ms) and each render; the Home strip and SAT chart keep their layout. Deviation from the critique: max 32 units, not 28 (28 gives 9.5 px at 320, under the 10 px AC; coordinator accepted 18:22). Measured min font on screen (headless Chrome, synthetic data, docs/evidence/2026-12-03_webui-3125): 320 px 10.6, 375 10.5, 414 10.6, 559 10.4, 667 landscape 10.6, desktop 1400 12.4 with viewBox 780x398 unchanged; getBBox overlap check 0 at all widths, EN/NL/DE/EL at 320 and 375, 4 h and 24 h windows. Test graph-phone-layout-3125.test.mjs 7/7, 0/7 on origin/dev data. Not verified: real phone, WebKit, landscape on a real device (bench-tester later).

2026-12-03 19:10 bench-tester on .63 (FS-only, c5c6dbd, OTGW-field-data/bench-63/2026-12-03_bench3125_beta526/results.md): geometry PASS, font 10.0-10.6 px at 320/375/414/667, no overlap or overflow, time labels complete, EN/NL/DE/EL at 320 ok, desktop 1400 unchanged. Caveats from the bench: .63 had no boiler and an empty history, so the plot data was synthetic (fetch override on the real assets); 'label not on data' judged visually at 320 and 667 only; 320 is up to 0.5 px under the 10.5 design value but at or above the 10 px AC. AC evidence: #1 bench + docs/evidence/2026-12-03_webui-3125 (10.5 px at 375), #2 getBBox overlap 0 at 320/375/414/559/667 and desktop shots before/after, #3 tests/webui/graph-phone-layout-3125.test.mjs 8/8, red on origin/dev. Not verified: a real phone, WebKit/Safari, a graph with real boiler data.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The Monitor graph (#gstrip, 780 unit viewBox) used 10 unit axis text, 4.1 px on screen at 375 px. For a card under 700 px wide it now uses a phone layout: text units = clamp(10.5 x 780 / cardWidth, 12, 32), margin, lanes, gaps and the time-label edge scale with the same factor, recomputed on resize and each render; from 700 px the static v2.html frame is restored unchanged, and the Home strip and SAT chart (drawPanelChart) keep their layout. Evidence: tests/webui/graph-phone-layout-3125.test.mjs 8/8, red on origin/dev data; full webui suite 127 files green; evaluate --quick 0 failed; headless Chrome, synthetic data, docs/evidence/2026-12-03_webui-3125: min font 10.4-10.6 px at 320/375/414/559/667, 12.4 px desktop unchanged, getBBox overlap 0 (also EN/NL/DE/EL at 320 and 375, 4 h and 24 h at 375); bench-tester on .63, FS-only beta.526+c5c6dbd (OTGW-field-data/bench-63/2026-12-03_bench3125_beta526/results.md): font 10.0-10.6 px at 320/375/414/667, no overlap, last time label complete, EN/NL/DE/EL at 320, desktop 1400 unchanged, settings diff empty. NOT verified: the plot data on the bench was synthetic (.63 has no boiler, empty history); 'label not on data' was judged visually only at 320 and 667, not at 4 h/24 h or NL/DE/EL with data; at 320 the text is 10.0-10.3 px on the bench, up to 0.5 px under the 10.5 design value (at or above the 10 px AC); Home strip and SAT chart were only checked for no overlap, no pixel compare; no real phone, no WebKit/Safari; PNG export from a phone now uses the phone layout. Deviation from the ux critique: max 32 units instead of 28 (28 gives 9.5 px at 320).
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-3052
title: 'Web UI SAT control-loop chart: y-axis label -10 C touches the axis line'
status: Done
assignee: []
created_date: '2026-11-25T10:06:00Z'
updated_date: '2026-12-07T05:47:34Z'
labels:
  - webui
  - ux
milestone: 2.1.0
dependencies: []
ordinal: 1155000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Seen in the bench screenshot S15 (OTGW-field-data/bench-63/2026-11-25_beta-candidate/screenshots/S15-light-1400.png): in the SAT control loop chart the first panel y label -10 C sits against the left axis line. Cosmetic, not a beta blocker.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 No y-axis label touches or crosses the axis line in the SAT control-loop chart, light and dark, at 390 and 1400 px
- [x] #2 Browser test or screenshot as evidence
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-27 otgw-ux-designer, diagnosis from bench screenshot S15-light-1400.png and v2.js drawPanelChart (~3659): the y value labels are left-aligned at x=2 and the axis line is at C_X0=34 (v2.js:3283). In a 10 px mono font a 5-character label such as '-10°C' is about 30 px wide, so it ends at about x=32 and leaves 2 px to the axis: it touches the line. Shorter labels ('30°C' 4 chars) leave 8 px, which is why only the -10 label looks wrong. The chart is shared with Monitor > Graph, so the fix applies to both. Fix in two parts. CSS (mine, in wt-ux, uncommitted until the bump commit): .axis-txt.yl{text-anchor:end} after .axis-txt.gtitle in v2.css. JS (otgw-webui): in drawPanelChart replace the value-label calls txtEl(2, ..., label) by txtEl(C_X0 - 4, ..., label, 'yl') for the three temperature labels, the '100%' and '0%' labels and the lane labels (graph_lane_on / graph_lane_off); the gtitle at x=38 stays. Result: every y label ends 4 px left of the axis whatever its length; a 5-character label starts at x=0 and is not clipped. Test: tests/webui, render the SAT page with satHist values spanning -10 to 30 and assert for every .axis-txt.yl that getBBox().x + width <= C_X0 - 3 and x >= 0; red on the current v2.js. Not verified: not run, v2.js is otgw-webui's file; the CSS alone has no effect until the JS passes the class.

2026-11-27 otgw-ux-designer: released to otgw-webui by coordinator decision (small v2.js change; the exact change above is the spec). I do not touch v2.js. He claims the task.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Code at origin/dev: v2.js:3989 txtEl adds text-anchor="end" for class yl, v2.js:3991 ylEl(yy,s) = txtEl(C_X0 - 4, yy, s, 'yl'); v2.js:3660/3663/3665 lane, percent and temperature labels drawn at x0 - r(4*s) with 'yl'; v2.css:300 .axis-txt.yl{text-anchor:end}. Tests in 13f38dba4: tests/webui/chart-ylabel-axis-3052.test.mjs (real drawPanelChart, asserts 7 labels end at x <= C_X0-3) and tests/webui/polish-3058-3052-browser.test.mjs (headless Chrome getBBox, right <= 31, left >= -0.5, widths 375 and 1400, page data-theme="light"). Screenshots docs/evidence/2026-11-27_webui-3058-3052/before|after/chart-1400.png opened this session: before shows -10 C against the axis, after shows a gap. Gaps: onl Risk that stays: Low: the label position is set by an SVG attribute independent of theme, so dark mode is very likely fine, but neither dark theme nor the real SAT page at 390 px was rendered and checked; a theme-specific font or CSS override could still make a label touch the axis unseen. Proposed follow-up: none || AC2 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Commit 13f38dba4 on origin/dev adds tests/webui/polish-3058-3052-browser.test.mjs (headless Chrome, getBBox assertion per y label at 375 and 1400 px) and before/after screenshots docs/evidence/2026-11-27_webui-3058-3052/before/chart-375.png, chart-1400.png and after/chart-375.png, chart-1400.png. Opened after/chart-1400.png and before/chart-1400.png this session: before shows '-10 C' touching the axis, after shows all labels right-aligned with a gap before the axis.

2026-12-06 otgw-webui, evidence re-run on lane ba-3262 (origin/dev e4f3ec5d5 + 3262): chart-ylabel-axis-3052 3/3 pass, polish-3058-3052-browser 4/4 pass (real v2.js in headless Chrome, 375 and 1400 px, light theme; before/after screenshots are in 13f38dba4). Not covered by a measurement: the AC wording 390 px (tested 375, narrower) and the dark theme (the test states that dark changes colour only, not position; no dark screenshot taken now).

2026-12-07 otgw-webui, remaining gap for AC1: my evidence covers 375 and 1400 px in the light theme only (chart-ylabel-axis-3052 3/3, polish-3058-3052-browser 4/4). 390 px and the dark theme are NOT measured; AC1 stays unticked until someone runs them (bench-tester in a Chrome session, or a test extension). No claim beyond that.

2026-12-07 otgw-webui, AC1 gap measured: tests/webui/polish-3058-3052-browser.test.mjs now runs the real drawPanelChart at 375, 390 and 1400 px in light and dark (screenshots OTGW-field-data/_comms/shots-3052/). 375 and 1400 px, light and dark: pass (4 rows). 390 px, light and dark: FAIL against our own 3 px bar: '100%' ends at 32.3 viewBox units, the axis line is at 34 (gap 1.7, about 0.8 CSS px; it does not touch or cross the line). Identical in both themes, so the theme is not the cause; the 375 px run ends before 31. Labels are anchored end at C_X0-4 = 30 (v2.js ylEl), the overhang past the anchor comes from glyph metrics at that scale. A wider left margin would clip the -10 C label (its left edge is already at about 0), so the fix is a layout choice for otgw-ux-designer, not a one-value change. The two 390 px rows are marked todo in the test, with the number. AC1 stays unticked.

2026-12-07 otgw-webui, AC1 closed by option B (otgw-ux-designer's choice, relayed by the coordinator 05:06): v2.js drawPanelChart: y labels anchored C_X0-6 (was -4) and bare numbers; the temperature unit moved into the panel title ('<title> (°C)', added by code for every kind t panel that has a unit, so identical in en/nl/de/el; the PID panel has no unit and gets none). Measured on the real drawPanelChart in headless Chrome (polish-3058-3052-browser, getBBox, bar: label ends 3 units before the axis): RED on origin/dev v2.js 6 of 9 fail (375, 390, 1400 px, light and dark; 390 px was the original gap 1.7), GREEN on the fix 9/9. Unit test chart-ylabel-axis-3052 3/3 (1 red on old v2.js via OTGW_V2_JS). Updated expectations: panel-chart-style 2/2, sat-chart-actual-flow 4/4; neighbours graph-panels 7/7, graph-time-axis-and-png-export 11/11, graph-phone-layout-3125 8/8. Screenshots after: OTGW-field-data/_comms/shots-3052-B/ (chart-390-dark viewed, synthetic). NOT verified: the per-language title on a real device (code-driven, not rendered in nl/de/el here), the Monitor graph's own phone layout label (separate code path, unchanged), other charts calling drawPanelChart besides Home strip and SAT loop.

2026-12-07 06:2x otgw-webui, bench result build 566+2099a05 on .63 (bench-tester), as relayed. DEVICE-MEASURED on the SVG DOM of #satHistChart: 13 y labels, all text-anchor end, bare numbers, right edge <= 29.5 (390 px) and 28.5 (1400 px) against the axis at 34; titles 'Room (SAT) · Outside (°C)' and 'Setpoint · Flow · Heating curve (°C)' carry the unit, Modulation, Flame and PID do not. NOT device-measured: the Home strip chart (that Home build only has the schematic svg), Monitor > Graph 'unchanged' (no before measurement; its labels are the '20°C' style without anchor, a separate code path I did not touch), nl/de/el titles, a chart with real history. Synthetic browser screenshots in OTGW-field-data/_comms/shots-3052-B/ are NOT from the device.

2026-12-07 06:5x otgw-webui, pushed e382ad563 (beta.566, with 3049). Bench 566+2099a05 and smoke 566+e382ad5 PASS as in TASK-3049. NOT device-measured (letterlijk): Home strip chart, nl/de/el panel titles, a chart with real history, clean device screenshots, dark credit box, SAT-tile credit. Tile height: bench measured +6 px for the tagged SAT tile at phone width against +3 on my list; the font change is intended, the cause (tag wrapping) is unproven, no AC bounds it. Heap remark of the bench-tester: a new min_free record appeared during his own 3-browser load, a quiet 10-minute repeat runs; not a push blocker. My screenshots are synthetic headless-browser pages, NOT from the device.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 13f38dba4 on origin/dev, first v2.0.0-beta.474; tests/webui/chart-ylabel-axis-3052.test.mjs and polish-3058-3052-browser.test.mjs exist; before/after screenshots in commit Commits: 13f38dba4. Earliest beta tag: v2.0.0-beta.474. Reason: Fix, browser tests and screenshots merged. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->

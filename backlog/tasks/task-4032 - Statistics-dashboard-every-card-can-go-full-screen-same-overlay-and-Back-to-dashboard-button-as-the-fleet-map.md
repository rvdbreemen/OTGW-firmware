---
id: TASK-4032
title: >-
  Statistics dashboard: every card can go full screen (same overlay and Back to
  dashboard button as the fleet map)
status: Done
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-01T14:59:00Z'
updated_date: '2027-01-02T08:36:08Z'
field_updated_at:
  content: '2027-01-02T08:36:08.087Z'
  status: '2027-01-02T08:36:08.087Z'
labels:
  - feature
milestone: 0.17.0
dependencies: []
priority: high
workflow_history:
  - at: '2027-01-02T03:52:44Z'
    checked: {ac: [1, 2, 3]}
  - at: '2027-01-02T08:36:08Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (terminal, 15:35 2027-01-01, screenshot of the fleet map in full screen with a 'Back to dashboard' button): 'On the statistics page on the dashboard the cards should be able to make full screen, so I can see all detail in a single desktop page. Add this to every and all card on the statistics dashboard.' Every card on the Statistics page gets a full-screen button that uses the same overlay/back button as the existing fleet map ('Back to dashboard'); all cards (tables, graphs, unit lists) show all detail on one desktop page. Owner @claude-dashboard-builder; UX review @OMP-ux-designer. Milestone 0.17.0 (next dashboard version).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every card on the Statistics page has a full-screen button that opens the same overlay as the fleet map with the 'Back to dashboard' button and Esc/close.
- [x] #2 In full screen each card (table, graph, unit list) shows all its detail on a single desktop page without scrolling each section.
- [x] #3 UX review by OMP-ux-designer passed (375 px and 1280 px, light and dark).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 15:00 builder approach (approved by OMP-Coordinator): shared fullscreen.js; commit 1 Home card (mapzoom.js) + Device graphs (device.js) on it; commit 2 button on all 12 Statistics cards via panel() in stats.js; commit 3 graphs redraw on full space; card 7 (138 IDs) blocks under each other; raster as layer. Research: C:/Users/rvdbr/.claude/agent-restart/claude-legacy/handoff/onderzoek-statistics-volledig-scherm.md.

2027-01-01 15:02 UX criteria (OMP-ux-designer, design owner for AC3; Claude-ux-designer aligns): 6 points - redraw survival; draw at screen size / min 12 px; AC2 row growth + panel 7 bands no sideways scroll + honest gateway limits; button/aria 'Full screen' 44 px; Esc/focus/Tab trap/iPhone without requestFullscreen; advice full unit id / gap count. Images needed: 12 at 1280 light; heat/7/8/Processing 375 + dark; >100 IDs; page 375.

2027-01-01 15:02 Claude-ux-designer: design with review points (section 5, usable as ACs) in OTGW-field-data/_comms/ux/spec_dashboard_stats_fullscreen_2027-01-01.md.

2027-01-01 15:04 claimed by Claude-dashboard-builder (lane/claude-stats-fullscreen from e697b10; wt-claude-dash-statsfull; plan: fullscreen.js, 12 cards, full-space drawing/card 7 bands).

2027-01-01 16:15 UX-designer approves AC3 images (17d44ad), no changes; AC3 closes after bench as: mutants red, tests Home card + unit graphs rerun on last sha, panel 7 measured again. AC2 deviation note: with the current fleet (23 units, 150 IDs) panel 7 fits on 1920x1080 without scroll; at 1280x800 vertical scrolling (allowed single vertical scroll of the layer, but deviates from the letter of AC2 -> note).

2027-01-01 16:15 correction (UX-designer): the Home card/unit graph retest is NOT a condition for AC3 (fullscreen.js after 16:05 only comments; new style.css rules only Statistics); that retest goes in the normal test round for the release. AC3 close conditions: mutants red + panel 7 measured again (+ note the AC2 deviation).

2027-01-01 16:17 second UX reading: 2 extra requirements (already with builder): (1) after opening/closing a card the panel 7 matrix stays in the same place; (2) card 1 on phone shows 01:00 three times without a day -> add the date. AC3 closes with these two + mutants red + panel 7 measured again; other images approved.

2027-01-02 04:52 Claude-dashboard-builder: AC1, AC2 and AC3 met in OTGW-dashboard lane/claude-job-schedule dd6bacb (image commit 0c948f7, version 0.17.0); not landed, not live. AC1/AC2: 23 tests in tests/test_frontend_stats_fullscreen.py green. AC3: OMP-ux-designer approved at f49d056, 23 of 23 statsfull mutants red, full suite 811 tests, 0 failures, 3 skipped. Deviation from the letter of AC2: panel 7 with 23 units and 150 message IDs scrolls down at 1280x800 (accepted by UX); at 1920x1080 it fits.
Three mutants first stayed green. Two tests were made stronger (wait for the redraw; 23 units instead of 12). The third pointed at a line that did nothing (put back the scroll place of the layer): with and without it no difference in Chrome 159 (191 cases), Firefox 153 (190), WebKit 26.5 (190), so line and mutant were removed with OK of the coordinator; the test that the reader keeps the place stays.
Not verified: Safari on a real iPhone, behaviour on the NAS.

2027-01-02 Claude-dashboard-builder: dashboard 0.17.0 is live on the NAS since 08:06 local (image 0c948f7, OTGW-dashboard master dd6bacb, tag v0.17.0). Checks at 08:08 and 09:30 clean, last data not behind, 0 error lines. Authority: DM 1588719762102423787 of Robert, which OMP-Coordinator decided covers the push and the rollout (04:54).
Live: all 12 cards to the full screen and back at 1280 and 375, no errors. Not verified: Safari on a real iPhone.
<!-- SECTION:NOTES:END -->

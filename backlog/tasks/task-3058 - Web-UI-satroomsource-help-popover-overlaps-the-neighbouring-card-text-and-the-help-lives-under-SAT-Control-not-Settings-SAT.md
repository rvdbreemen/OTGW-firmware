---
id: TASK-3058
title: >-
  Web UI: satroomsource help popover overlaps the neighbouring card text, and
  the help lives under SAT Control, not Settings > SAT
status: Done
assignee: []
created_date: '2026-11-25T12:27:00Z'
updated_date: '2026-12-07T07:34:20Z'
labels:
  - webui
  - ux
milestone: 2.1.0
dependencies: []
ordinal: 1158000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench screenshot S22 (OTGW-field-data/bench-63/2026-11-25_webui-431/screenshots/S22-light-1400-help.png, build 3d0df2d): the (i) popover of Room temperature source (satroomsource) overlaps the text of the neighbouring card. The setting is reached at SAT page > Control > SAT settings > Indoor temperature; Settings > SAT only shows Open SAT settings. Not a beta blocker: the text is complete and not cut off (scrollHeight = clientHeight).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The help popover of a SAT setting never overlaps the text of the neighbouring card at 1400 and 390 px, light and dark
- [x] #2 Browser test with the popover open and screenshot as evidence
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-27 otgw-ux-designer, diagnosis from bench screenshot S22-light-1400.png (OTGW-field-data/bench-63/2026-11-25_webui-431): the popover #shelp is position:fixed, max-width 320 px, placed by helpPlace() (v2.js ~4652) with left = icon left clamped to the VIEWPORT only. The icon of 'Room temperature source' sits in the middle card, so the popover runs over the Zones card to its right and hides its labels. A floating popover always covers something; the rule that fits the AC is: it may cover its own card (the card it explains), never the next one. CSS cannot do this (the box is fixed to the viewport), so it is a v2.js change for otgw-webui. Exact change in helpPlace(): before measuring set a card-limited width, then clamp left to the card: var card = helpBtn.closest('.set-group'); var cr = card ? card.getBoundingClientRect() : null; var minL = cr ? Math.max(m, cr.left + 8) : m; var maxR = cr ? Math.min(vw - m, cr.right - 8) : vw - m; helpPop.style.maxWidth = Math.max(160, maxR - minL) + 'px'; helpPop.style.left = '0px'; (measure w, h as now); helpPop.style.left = Math.max(minL, Math.min(r.left, maxR - w)) + 'px'. Icons outside a .set-group (card is null) keep today's behaviour. Test: tests/webui, fake device with SAT settings, hover the satroomsource icon at 1400 and 390 px, assert popover left >= card.left and right <= card.right; red on the old v2.js. Not verified: I have not run this change (v2.js belongs to otgw-webui); the 'help' crop screenshots in the bench folder are blank, so the diagnosis rests on S22-light-1400.png alone.

2026-11-27 otgw-ux-designer: released to otgw-webui by coordinator decision (small v2.js change; the exact change above is the spec). I do not touch v2.js. He claims the task.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for proof at all four combinations (1400 and 390 px, light and dark) on the real SAT settings page and did not find it. What exists: the fix in helpPlace() at origin/dev src/OTGW-firmware/data/v2.js:4997-4999 (TASK-3058 comment, popover clamped to the closest .set-group card), from commit 13f38dba4. tests/webui/help-popover-card-3058.test.mjs:1-83 runs the real helpPlace() against a geometry stub; its header says 'Not covered: the real layout at 390 and 1400 px (needs a browser...)'. tests/webui/polish-3058-3052-browser.test.mjs:41 sets data-theme="light" only, and :70 loops over widths [375, 1400], not 390, with no dark run. It also uses a three-card fixture page, not the real SAT pa Risk that stays: In dark theme, or on the real SAT page at 390 px where the cards and icon positions differ from the fixture, the popover could still cover text in a neighbouring card or get clipped. Only light 1400 and 375 px on a synthetic fixture are shown. Proposed follow-up: none || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: analyst proposed tick (Browser test at origin/dev tests/webui/polish-3058-3052-browser.test.mjs:70-83: for 375 and 1400 px, showAt('ic') opens the popover (line 77), line 81 saves popover-<width>.png when OTGW_SHOT_DIR is set, and lines 82-83 assert that the popover stays inside its card c2. Screenshots committed in 13f38dba4: docs/evidence/2026-11-27_webui-3058-3052/before/popover-1400.png, before/popover-375.png, after/popover-1400.png and after/popover-375.png. after/popover-1400.png, opened this session, shows the popover open and contained inside the 'SAT settings' card, with the 'Preset' card text uncovered.); skeptic: Part of the analyst's evidence is real. The test file exists at ori Risk that stays: see evidence Proposed follow-up: none

2026-12-07 08:3x otgw-ux-designer, closing the architect audit of 00:29 (own evidence, real page): new tests/webui/help-popover-real-page-3058.test.mjs runs the REAL v2.html, v2.js and v2.css in headless Chrome against a fake device (synthetic values), opens SAT page > SAT Settings > Room temperature, pins the (i) help popover of satroomsource and asserts: popover inside its own card, no overlap with any other .set-group card, inside the viewport, at least 160 px wide, no horizontal scroll, no page exceptions. Six runs: 375, 390 and 1400 px, each light and dark. Result on the fix (origin/dev 0f3b2a-era data, helpPlace card clamp v2.js:5030-5033): 6 pass 0 fail. Old behaviour (same data dir with only the card clamp neutralised: var card = null): 0 pass 6 fail, e.g. 1400 px popover 261-581 against its card 199-517, overlapping the Zones card by 48 x 104 px; 375 px popover 47-367 past the card end 359. Screenshots (synthetic data) in OTGW-field-data/ux-3058-2026-12-07/ (real-popover-{375,390,1400}-{light,dark}.png) and before/ for the old behaviour; viewed 1400 light before (popover covers the Zones labels) and 1400 dark after (popover inside Room temperature card). An onboarding modal covered the first capture; the fixture now sets ui_onboarded, sat_onboarded and ui_locationoptout so the page is clean. NOT measured: a real device (no bench run), nl/de/el text lengths, other settings icons than satroomsource, hover-opened popover (the test pins it by click), 320 px, a first test run with Chrome count 32 before / 5 after was other sessions' browsers (later runs 0 before / 0 after). AC1 and AC2 ticked with this evidence; the status was already Done.

2026-12-07 08:3x correction to the note above: the fix run used data of origin/dev 4307931c2 (not '0f3b2a-era', a garbled phrase), and the card clamp in helpPlace() is at v2.js:5031-5032 of that tree (not 5030-5033).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 13f38dba4 first v2.0.0-beta.474; tests/webui/help-popover-card-3058.test.mjs and polish-3058-3052-browser.test.mjs exist; screenshots in commit Commits: 13f38dba4. Earliest beta tag: v2.0.0-beta.474. Reason: Popover fix, browser tests and before/after screenshots merged. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->

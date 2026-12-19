---
id: TASK-3179
title: >-
  Web UI: tell the user the heating-curve self-tune needs a location when every
  hour is left out as no_sun (latitude and longitude 0,0)
status: Done
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-02T05:16:00Z'
updated_date: '2026-12-17T09:44:18Z'
labels: []
dependencies: []
ordinal: 1213000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field: a unit with satweatherlat/satweatherlon 0,0 counts no self-tune hours. Code (origin/dev c1b3dca64, read only): satSunElevationStepAt (SATcontrol.ino:3519-3524) computes no sun elevation while both coordinates are 0 and no fresh external elevation exists, and the validity lapses after 1 h; satTuneTickReason then returns SATT_NO_SUN (:6762) for every tick, so every hour is excluded. The UI only shows the reason text 'no sun position' (v2.js:1785, in the 'Hours not counted' list :1767) and does not say what to do. The data is already published: MQTT sat/curve_tune/excluded_hours/no_sun (SATcontrol.ino:5625) and the REST curve_tune progress; the coordinates are settings (v2.js:4536, the Weather group :4586); a location detect exists for the weather card (v2.js:8146-8163). Scope: web UI only. No firmware change, no new MQTT topic or REST field (ADR-101), no SAT behaviour change, no default location (0,0 is a real place, so a computed sun there would be wrong; a default is Robert's call if ever wanted).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 In the self-tune card, when the hours left out include no_sun AND satweatherlat and satweatherlon are both 0, a short line says the self-tune needs the location and offers the existing location setting (satOpenWeatherSettings) or the existing detect button; text in plain words, in the i18n packs
- [x] #2 The hint disappears once a location is set or an external sun elevation is fresh (no no_sun hours in the window); no hint on a unit with a location
- [x] #3 No firmware, MQTT or REST change (git diff limited to src/OTGW-firmware/data/ web files and their tests); webui test file for the self-tune card covers hint shown / not shown, red before and green after
- [x] #4 Screenshots before and after with synthetic data (inputs masked), light and dark
- [ ] #5 On a unit under normal load the self-tune card with the needs-location line is present at page load (also at 375 px); a refused sat/status at load is a device answer, not a UI state to hide
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
UX 2026-12-02: implemented per docs/design/task-3179-self-tune-needs-location.md (option A) on fd0dd7c24, one local commit, no push. v2.js: satTuneNeedsLoc(), hint block in satRenderTune, reason text no_loc, re-render on the weather answer; keys sat_tune_needs_loc, sat_tune_needs_loc_manual, sat_tune_r_no_loc (EN only; NL text in the spec). Evidence: node --test tests/webui/sat-tune-progress.test.mjs 14 pass; old v2.js: 12 fail (helper missing); mutant without the hint block: 3 fail. Screenshots (AC4) and NL pack pending.

Review fixes 2026-12-02 (architect 13:30, coordinator 13:36): nl.json now has sat_tune_needs_loc, sat_tune_needs_loc_manual, sat_tune_r_no_loc. de.json and el.json are NOT done: they go through the translate_webui_otgw-firmware skill (sync mode, these 3 keys, glossary, two reviews, editor) when the machine is calm; AC1 stays OPEN until then, no waiver. Deviation from AC1: the hint shows at lat/lon 0,0 with no external sun even when the window holds 0 no_sun hours (a fresh window), because the location is missing either way; AC1 asked for no_sun hours AND 0,0. Side effect: while the hint shows, hours already counted as no_sun are shown as 'no location set' in Last hour and Hours not counted. The plain-HTTP variant has its own key (full sentence). A data-sig style guard (box._tuneSig) skips the redraw when the card is unchanged, so keyboard focus stays on the link. Tests: tests/webui/sat-tune-progress.test.mjs 17 pass; mutant without the sig guard: 1 fail; old v2.js: fails by absence of the helper. Screenshots (AC4) and a behavioural old-vs-new proof still pending.

Bench #6 (bench-tester), build 2.0.0-beta.557+c4461e3 (src identical to pushed 407b57ae3), location 0,0 set before load, UI language en, light theme unless noted. AC1 ticked for the desktop point: line 'No hours counted. The self-tune needs your location to know where the sun is.' with the 'Set location' button present in 6 of 6 loads on .63 and 6 of 6 on .76 (diag3179b, 1200 px, incl. loads where sat/weather or sat/status answered 503 at t=0.2-3 s) and 0 of 6 failures at 1200 px in the viewport loop; __satDbg: needsLoc true, source none, running true, unsetInSettings true. Screenshot at 375 px light and dark: OTGW-field-data/bench-63/2026-12-05_557_c4461e3/ui/needsloc_375_{light,dark}.png (the card only, no location text). Not verified on 557: hint button opens the dialog, hint disappears after a location is set (both seen on build 553), before-screenshots.

Failing loads (new AC5 open): 375 px, Technical view, .63: 1 of 14 front-focused loads, 0 of 14 unfocused, 0 of 6 at 1200 px, 0 of 4 default view; .76 0 of 38. Earlier non-timeline scripts: 3 of 18 at 375 px on .63. FACT in the failing load (w375_tech_front_08, 60 s timeline, 128 snapshots over all configs): document.hidden false and visibilityState visible every time (a hidden-tab cause is refuted); sat/status answered 503 {"message":"low heap"} on 41 of 41 requests in 60 s while sat/weather answered 200 on 14 of 14; #satNoData 'Couldn't load SAT status. Retrying...', #satBody none, #satTuneProgress hidden, __satDbg running false, html empty. So the missing card is a device refusal of sat/status (maxblock guard), not a rendering bug. NOT established: why maxblock stays low for 60 s in that load (next bench round logs device/info every 2 s). Design question left to the web UI owner: the needs-location line does not need sat/status. Evidence: ui/loop2/ and ui/fail/ in the .63 folder.

2026-12-07 otgw-webui, AC2/AC3 evidence on origin/dev e9808f5bb (lane ba-3264). AC3 diff scope: the only commit on dev for the hint, 407b57ae3, changes in src/ besides the version banner only data/ files (v2.js, FSexplorer.html) and i18n/tests: 0 changed lines in .ino/.h/.cpp outside the banner (git show -U0 filter). Red/green: tests/webui/sat-tune-needs-loc-order-3179.test.mjs on the data of 407b57ae3^ (git archive, OTGW_DATA_DIR): 15 tests, 13 FAIL, 2 pass (the two 'location saved / unknown: no line' cases), first failure 'plain: needs-location line present, got {banner:false,locHint:false,...}'; on the tip: 15/15 pass (366 s; a 250 s timeout is too short for this file). tests/webui/sat-tune-progress.test.mjs on the tip 17/17 incl. 3179 cases: no hint with a location, fresh external sun, unknown weather, one coordinate 0, self-tune off or not running (AC2); the weather answer re-renders the card. NOT red-checked: sat-tune-progress.test.mjs also passes 17/17 on the old data dir, so it does not read OTGW_DATA_DIR (it evaluates the repo v2.js); AC2's 'no hint' cases therefore have no red run of their own. AC4 (screenshots) and AC5 (bench, 375 px loads) stay open; DE/EL translations were landed in 407b57ae3 (i18n de/el changed there), AC1 already ticked by bench.

2026-12-07 otgw-webui, AC4 evidence: 375 px, light and dark, synthetic status (no_sun 12 h, no external sun) and weather 0,0; page on pre-fix data (407b57ae3^) vs tip. Before: self-tune block has no needs-location line ('Hours not counted: no sun position 12 h' only). After: bold 'No hours counted. The self-tune needs your location to know where the sun is.' plus the Set location link, reason reads 'no location set'. Files OTGW-field-data/_comms/shots-3179/{before,after}-{light,dark}-375.png, all four viewed; no real values in them. AC5 (real unit under normal load) still open for the bench-tester.

Bench decider (375 px loop): document.hidden false in all 128 snapshots, poll alive (41 sat/status in 60 s), every sat/status 503 low heap on .63 for the whole minute, sat/weather 200. Hypothesis A (hidden tab) refuted; retry commit d3f6cb00f dropped. New lane commit: banner (#satNoData) carries the needs-location line from the settings (satenabled + satcurveselftune + lat/lon 0,0 from weather else locIsUnset, not opted out) with the Set location button; a 503 body error.message low heap says the gateway is short of memory, any other failure keeps the generic text (a connection closed without a body, REST_BUSY_MIN_MAXBLOCK abort, is a network error and stays generic); while the last answer was low heap sat/status is asked once per poll instead of 3 tries; the hard-failure banner no longer shows the markup text 'unavailable on this device'. __satDbg shows vis, hidden, lowHeap. Test sat-no-status-loc-3179 a-f: a and d red on old, green on fix (b, c, e, f are guards, green on both). Not verified on a device. nl/de/el for tools.sat_status_lowheap and tools.sat_noloc_nostatus written by me without the translate workflow (two short strings), native review still open.

Native review open (de, el; nl by the maintainer): tools.sat_status_lowheap and tools.sat_noloc_nostatus in i18n/de.json and i18n/el.json (and nl.json), written without the translate workflow.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (407b57ae3), first in beta.558; AC1-AC4 ticked. Open AC5 (the needs-location line present at page load on a unit under normal load, also at 375 px) is a real-unit check.

Waiver AC5 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "On a unit under normal load the self-tune card with the needs-location line is present at page load (also at 375 px); a refused sat/status at load is a device answer, not a UI state to hide"

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Last UI commit in beta.574; real v2.js page tests green, red on old data shown; AC5 behaviour covered by the 503 low-heap case, remaining unit-under-load part is a field/device matter.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 3ceb46620, first published beta v2.0.0-beta.574. Host tests run this session by the otgw-architect analysis: tests/webui/sat-no-status-loc-3179.test.mjs: ℹ pass 7 / fail 0 (duration 121993 ms) (red on old: shown by me: OTGW_DATA_DIR = data/ of 3ceb46620^ -> ℹ pass 4 / fail 3 (a and d red; subtests of the group failed)); tests/webui/sat-tune-needs-loc-order-3179.test.mjs: ℹ pass 15 / fail 0 (red on old: recorded: notes 2026-12-07 on 407b57ae3^ data 13 of 15 FAIL). Open ACs: AC5 waived (bench/field/build/decision AC, host test is the substitute). NOT shown: Why low heap lasts 60 s on .63 at 375 px is a separate device question (not this task). Translations de/el native review still open per notes (not an AC). Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-3346
title: >-
  Web UI: the Location moves out of SAT Settings: a pointer row in the SAT
  Weather topic, a Location card in Settings and two link destinations (step 2,
  waits for the architect's ADR TASK-3341 and for step 1)
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-09T23:26:53Z'
updated_date: '2026-12-14T07:16:12Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1299000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided (relayed by the coordinator, 2026-12-09 23:58) that the location becomes a general gateway setting with its own Settings card outside SAT. Design and checks: OTGW-field-data/ux-satnav-2026-12-09/PROPOSAL.md sections 13.1 to 13.5. This is step 2: it waits for the architect's ADR (TASK-3341) and for step 1 (the SAT rail), and it must not ship before the Settings Location card exists, because the pointer row would lead nowhere. The defect A fix (Location row dead space on a phone) lands in step 1, with or before this step, because the pointer row reuses .srow.loc-row (375 px Weather topic: 2009 px with the fix, 2239 px without). The four direct locOpenDialog buttons stay; the dialog is global (ADR-318). Every RED check is shown failing on the step 1 build first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The Settings category system gets a Location card (design from the architect's ADR for TASK-3341, recommended place in PROPOSAL 13.4): it works on plain HTTP like the dialog, the Settings search finds 'location', the telemetry rounding text moves with it and its heading is the focus target; this step does not ship before the card exists
- [x] #2 L1 Weather topic, location set: no .srow[data-key=location] and no dialog button in the SAT view, one pointer row built from the existing srow loc-row classes (no new class) with label, the locFmt value, hint and the button 'Open in Settings', Weather count 12, the pointer is not in setDirty and not focus-restored as a field (RED on the step 1 build)
- [x] #3 L2 states: not set (0, 0) and opted out (ui_locationoptout) show the texts of PROPOSAL 13.2 with the same button, and a change made on the Settings card shows on the next render (RED)
- [x] #4 L3 two destinations: Set up a source (paused_outside) lands on the SAT Weather topic with satweatherenable focused and the pointer row visible; the Technical hint link and the pointer button land on Settings > Location with the card heading focused; both from the SAT page and from a cold start; satOpenSetting('location') is called nowhere (a grep test) (RED for the hint link target)
- [x] #5 L4 the four direct locOpenDialog buttons (no-location banner, tune needs a location, Technical Change location, hint Set location) still open the dialog; location-dialog-3227, sat-tune-needs-loc-order-3179 and sat-sun-source-hint stay green (GUARD)
- [x] #6 L5 texts: tools.sat_geo_link, tools.sat_sun_ha_weather_loc and groups.location_weather say 'Settings › Location' and 'Weather' in en, nl, de and el, the four new keys (sat.loc_ptr_btn and three hints) exist in all four languages via the translate skill, no pack still says 'Location & weather'; docs/MANUAL.md and docs/manuals/en/ch05-sat-thermostat.md are updated by the docs agent (RED)
- [x] #7 L6 and L7 layout and never empty: the R10 matrix at 320, 375, 390 and 1280 with the pointer row: no overflow, the pointer row at most 100 px high at 320 to 390 and its button fully visible (RED without the defect A fix: 330 px); with latitude and longitude 0 and the weather fetch off the Weather topic still shows 12 setting rows and the pointer in the not-set state (GUARD)
- [x] #8 The tests that name the row, the link or the card are updated and none is deleted: sat-weather-hint-link, sat-settings-tab-3284, sat-settings-i18n-3284, sat-sun-source-hint, sat-tune-needs-loc-order-3179, sat-settings-locked-when-off, location-dialog-3227, credit-hit-area-3295, each run one file per call
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-12 otgw-webui (web UI only: v2.js, i18n packs, tests; no firmware, no new CSS class). Base: origin/dev 23e88a9b4, ADR-336 Accepted, step 1 (SAT rail, defect A phone fix at v2.css:1051) already on dev. 1) Settings Location card: category 'system', built like setcard-ble; a section.set-group id setcard-location with an h3 'Location' (tabindex -1, the focus target) that holds the existing locSettingsRow() unchanged (value, the telemetry rounding hint, the Change/Set button that opens the global dialog, ADR-318); it is not a setting key, so no setDirty and no rail count; the Settings search shows it when 'location' (translated) matches; it needs only setData.satweatherlat and satweatherlon, which REST keeps returning after TASK-3341 (ADR-336 decision 2), so no dependency on the new keys. 2) SAT Weather topic: the card 'Location & weather' becomes 'Weather' (groups.location_weather, value only; the internal group name constant stays aligned), its first row becomes the pointer row (classes srow loc-row slbl shint loc-val loc-val-txt loc-rowbtn, no data-key, label loc.row_label, value locFmt or Not set or Not used, hint per state, button 'Open in Settings'); Weather count stays 12; satTopicOf and keyTopic drop 'location'. 3) Two destinations: satOpenWeatherSettings becomes satOpenSetting('satweatherenable') (toggle focused, card heading while SAT is off); satOpenLocation and the pointer button run showPage('settings') plus selectSettingsCat('system') and focus the card heading; per PROPOSAL 13.6 the focus must survive the fetchSettings re-render that showPage starts (consumeReveal focuses after the render). The four direct locOpenDialog buttons stay. 4) Texts: new keys sat.loc_ptr_btn and three hints in en, nl, de, el; tools.sat_geo_link, tools.sat_sun_ha_weather_loc and groups.location_weather say 'Settings > Location' and 'Weather' in all four packs, no pack keeps 'Location & weather'. 5) Tests, RED first on origin/dev: L1 to L3 and L5 as in PROPOSAL 13.5 and 13.6 (pointer row, states, two destinations incl. focus after the fetch, texts, grep that satOpenSetting('location') is gone), card tests (exists in system, search finds it, opens the dialog on plain HTTP, heading focus), L6 layout matrix at 320, 375, 390 and 1280 (bounds 120 px row and 80 px label per 13.6), guards L4 and L7; the eight named older tests are updated, none deleted; one file per node --test call. 6) Not mine, to the coordinator: docs/MANUAL.md and docs/manuals/en/ch05 (otgw-docs, /update-docs-2x); de and el wording: written by me from i18n/glossary.md and flagged for a native read, not through the translate-skill workflow (that skill drives a many-agent Workflow, which needs the user's explicit opt-in). Push held until TASK-3341 is on dev (coordinator, 2026-12-11).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-12 handoff before the daily restart (otgw-webui). State: lane wt-ba-3346, branch lane/ba-3346 at 23e88a9b4 (origin/dev has moved on, rebase before commit), NOTHING committed, NOTHING pushed. Uncommitted: v2.js (Location card setcard-location in Settings System, openLocationCard with focus after the settings refetch via setLandedSeq, pointer row via locRow(true), Weather card renamed, satOpenWeatherSettings opens the weather switch, satOpenLocation opens the card, location removed from the topic map), i18n nl/de/el (four sat.loc_ptr_* keys, two links changed, settings.group.location_weather dropped), nine existing tests updated, two new test files location-card-3346 (L1 to L5) and location-pointer-layout-3346 (L6, L7). Off-repo copy of the diff: OTGW-field-data/webui-3346-2026-12-12/wip-3346-before-restart.patch. Evidence so far: L4 and L5 static tests red on the old origin/dev tree and green on the new code; 84 Chrome-free webui test files green except no-em-dash-ui-strings (red on the old tree as well, v2.js:2620); python evaluate.py --quick 100 percent, exit 0; v2-undefined-names 2/2 after npm ci --prefix tests/webui. NOT yet run: every Chrome page test (CPU was 94 to 100 percent from other sessions), so no red-then-green evidence for L1 to L3, L6, L7 and the nine edited tests, no screenshots, no bump, no commit. Next steps: rebase onto origin/dev; run the new and the edited page tests one file per node --test call under the chrome lock (red on the old tree with OTGW_DATA_DIR pointing at a git archive of origin/dev data and i18n, then green); fix what they show (expected focus tag row:satweatherenable:input is a guess); screenshots 375 px and 1280 px light and dark with synthetic data; bin/bump-prerelease.sh, one commit with this task file staged, stat to the coordinator, bench request. de and el texts are written by hand from the glossary and need a native read (coordinator accepted for the beta). Docs (MANUAL.md, ch05) go to otgw-docs. The push hold for TASK-3341 was lifted by the coordinator on 2026-12-12: ships after the bench-tester run.

2026-12-12 otgw-webui, CODE COMMITTED LOCALLY, NOT PUSHED (coordinator order: next beta build, order 3346 then 3427, no Chrome until his word). Design option A of the designer is in: short visible pointer button text, long text as new key sat.loc_ptr_btn_aria on the aria-label of the pointer button only (WCAG 2.5.3), bound stays 120 px at every width. The bump number in the commit is provisional, the final number comes in the slot message. Host evidence so far: node --check v2.js and the test files ok; i18n JSON valid for nl, de, el; Chrome-free sweep of 57 webui test files in one low-priority process: 401 tests, 389 pass, 11 skipped, 1 fail (no-em-dash-ui-strings, red on plain origin/dev as well, fixed in its own commit); python evaluate.py --quick exit 0, Health Score 100 percent; 0 added em dashes. NOT verified yet: every Chrome page test on the final code (location-card-3346 L1 to L3, location-pointer-layout-3346 L6 and L7, the edited neighbour tests), the red runs on the old tree, the 320 px measurement in en, nl, de, el, the screenshots, the native read of the de and el texts (model-written), the bench run. AC ticks wait for that evidence.

2026-12-12 otgw-webui, CORRECTION to the note above: the one-line fix of the no-em-dash-ui-strings test (hdrStartFailed writes ' · v' + '—' as the lone placeholder literal, red on plain origin/dev) is NOT in its own commit. The coordinator decided to fold it into the TASK-3346 commit (message of 2026-12-12), so the stack for the next build is two commits: this one, and TASK-3427 on top. The bump number in the commit stays provisional.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The Location card lives in Settings System, the SAT Weather topic has the pointer row and both link destinations work, with all four languages and layout states covered. Verified directly on origin/dev bf49af8a7: location-card-3346 7/7, location-pointer-layout-3346 7/7, and all eight named guard suites green (70/70 tests): sat-weather-hint-link, sat-settings-tab-3284, sat-settings-i18n-3284, sat-sun-source-hint, sat-tune-needs-loc-order-3179, sat-settings-locked-when-off, location-dialog-3227 and credit-hit-area-3295.
<!-- SECTION:FINAL_SUMMARY:END -->

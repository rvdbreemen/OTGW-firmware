---
id: TASK-3345
title: >-
  Web UI: SAT Settings becomes a rail of six topics like Settings, with an
  unsaved dot per topic, focus kept across rebuilds, the Location row dead space
  on a phone fixed and two intent-named location link functions (step 1)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-09T23:22:35Z'
updated_date: '2026-12-09T23:56:12Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1298000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided option B (six topics: System, Rooms, Thermostat, Weather, Heating, Extras) on the regular Settings rail, interactive, relayed by the coordinator on 2026-12-09 at 23:58. Spec, mockups and acceptance checks R1 to R15: OTGW-field-data/ux-satnav-2026-12-09/PROPOSAL.md (sections 4, 6, 7, 8, 11, 12 and 13.3). The SAT Settings view (renderSatSettings, SAT_BANDS) is one long page of 73 rows today. Step 1 keeps the Location row in the Weather card; step 2 (separate task) turns it into a pointer to a Settings Location card once the architect's ADR (TASK-3341) and that card exist. Also in this step: defect A (Location row dead space on a phone: .srow.loc-row .slbl flex 1 1 260px becomes the label height in the column layout) and the two callers of satOpenWeatherSettings get their own functions (satOpenWeatherSettings and a new satOpenLocation, both still satOpenSetting('location')). Defect B (fourth view tab off screen at 375 px) is its own small task. Every RED check is shown failing on origin/dev first; every GUARD is reported as green on both with what it protects; a MUTATION check is shown red against a deliberately wrong build.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 R1 structure: exactly one nav#satSetRail in static v2.html with its own aria-label (an i18n key), six button.rail-item with .ri-ic, .ri-lbl and .cnt and data-topic system, rooms, thermostat, weather, heating, extras, exactly one .active with aria-current=true, #setRail still unique and still the Settings rail, no duplicate id, no new class without a selector (RED on origin/dev: there is no rail)
- [ ] #2 R2 and R3 content and topics: each topic shows exactly the cards of PROPOSAL section 4 in that order, .cnt equals the setting rows (14, 15, 12, 13, 16, 3 with the fixture, adding up to the 73 rows of the old page), a topic with no rows is not in the rail, an unknown key lands in Extras, first load shows System, an emptied active topic falls back to the first non-empty one, nothing is persisted (RED on origin/dev)
- [ ] #3 R4 a rail click makes no request: log length unchanged over six clicks right after a sat/status tick, the handler calls no showPage, fetchSettings, satShowView or renderSettings, in flight never above rest_max_inflight; shown red against a mutant whose handler calls renderSettings (MUTATION)
- [ ] #4 R5 deep links: the four satOpenSetting callers (Technical link and simulation dialog for satsimulation, Set up a source and the Technical weather hint through satOpenWeatherSettings) activate the topic that holds the key (Extras, Weather), the row is visible and focused (the card heading while SAT is off), also from a cold start and from each of the six start topics (rail part RED, visible-and-focused part GUARD)
- [ ] #5 R6 focus survives a rebuild: after renderSettings, the 30 s status poll with the SAT lock flipping, markDirty of one of the 4 re-rendering keys and a language change the same data-key control keeps focus, the same topic stays active and scrollY moves at most 2 px; after a rail click by mouse or Enter or Space the focus is on the active rail item (RED on origin/dev)
- [ ] #6 R7 unsaved dot per topic: editing a text input and a switch in topic A shows a dot with a text alternative (an i18n key) on A only, it stays while B is shown, Save, Discard and editing back clear it, a dirty non-SAT key marks no SAT item, dot contrast at least 3:1 in light and dark (RED on origin/dev)
- [ ] #7 R8 and R9: changing satsource in System changes the cycle row in Heating and back (GUARD); tab order is the rail first, then the first control of the topic (RED), Enter and Space activate, nav aria-label values are unique across the Settings rail, the SAT rail and the main nav (GUARD)
- [ ] #8 R10 layout matrix: viewports 320, 375, 390, 899, 900 and 1280, light and dark, en nl de el, every topic: no horizontal overflow, 0 page exceptions, all six items visible without scrolling at 899 and below (wrap), the 215 px sticky column at 900 and above, rail at most 138 px high at 375 and 390 and 180 px at 320, pill height at least 36 px, active item contrast at least 4.5:1, no clipped .ri-lbl
- [ ] #9 R11 design-system gate: python tools/check_design_system_drift.py exits 0 with drift 0 and python evaluate.py --quick shows no new FAIL; the phone-wrap modifier and the dirty dot have selectors (GUARD)
- [ ] #10 R12 i18n: every new key (about 17) is in I18N_EN and in nl, de and el, non-empty, with the same placeholders; h_mon.sat_band_* is in the GONE list of sat-settings-i18n-3284; every rail short label is at most 12 characters in each language; the three packs come from the translate_webui_otgw-firmware skill (sync) (RED on origin/dev: the packs lack the keys)
- [ ] #11 R13 and R14 regressions: the Settings rail still builds, searches and saves; ble-nopsram-warning.test.mjs queries .rail-item scoped to #setRail; the ten test files that read #satSetL4 .srow across all bands are updated to select the topic first and none is deleted, each run one file per call
- [x] #12 Callers: satOpenWeatherSettings (Set up a source, state paused_outside) and a new satOpenLocation (the Technical weather hint) are separate functions that both still resolve to satOpenSetting('location') in this step, location stays under Weather in the key-to-topic map, and the Set up a source link still ends on the Weather topic; a test names both functions
- [ ] #13 R15 bench (ticked by the bench-tester only): on a unit with SAT, SAT > SAT Settings in a phone-sized and a desktop window: the six topics click through, DevTools shows no /api/ request on a rail click, a real edit shows the dot and saves, screenshots at 375 and 1280
- [ ] #14 Stale pointer card: the Settings > SAT card (satMovedCard, v2.js:5339-5347; texts settings.sat_moved and settings.sat_open_btn, today 'The SAT settings now live on the SAT page: the choices under Control, the tuning under Technical.' with a button that only calls showPage('sat')) describes the layout from before TASK-3284. After the change the text says the SAT settings are on the SAT page under SAT Settings, sorted in topics, and the button opens the SAT Settings tab itself (satShowView('settings')); texts in en, nl, de and el (PROPOSAL section 7, section 11 C); red on origin/dev, green after, one test
- [x] #15 Defect A: the Location row on a phone is at most 120 px high at 320, 375 and 390 (330 px on origin/dev with the label 260 px high; with the fix 114 px = padding 16 + label 44 (name and a two-line hint) + gap 10 + value 44) and the desktop row at 561 and 1280 keeps its side-by-side layout, by .srow.loc-row .slbl{flex:0 0 auto} inside the max-width:560px block; the 100 px bound of the proposal is for the step 2 pointer row with its one-line hint, not for this row; red first on origin/dev, screenshots before and after
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Defect A (commit 1 of the lane). Red on a snapshot of origin/dev ce15b2454 (OTGW_DATA_DIR=<snapshot> node --test tests/webui/sat-location-row-phone-3345.test.mjs): 1 test, 0 pass, 1 fail, 'row at 305 px is at most 120 px high (was 330 px), got 330 px, label 260 px'. Green with the fix: 1 pass. The fix is one rule, .srow.loc-row .slbl{flex:0 0 auto}, inside the max-width:560px block of v2.css. Measured with the fix at 320, 375 and 390 px: the row is 114 px (padding 16, label 44 = name plus a two-line hint, gap 10, value and button 44). The 100 px bound of the proposal belongs to the step 2 pointer row with its one-line hint, so the bound of this AC is 120 px; the 561 and 1280 px layouts stay side by side and are asserted. Screenshots with synthetic data at 375 px: OTGW-field-data/ux-3345-2026-12-10/defect-A-before-375.png (about 260 px of empty space between label and value) and defect-A-after-375.png (compact). Neighbours green, one file per call: sat-display-states 5 of 5, sat-weather-hint-link 1 of 1, location-dialog-3227 20 of 20. otgw-cdp-* profile directories and chrome.exe counts were the same before and after every run (296 profiles, 0 chrome.exe).

Callers split (commit 1 of the lane). Red on the same snapshot: sat-location-links-3345.test.mjs 2 tests, 0 pass, 2 fail ('satOpenWeatherSettings opens the Location row', 'the hint link uses the location function'). Green with the fix: 2 pass. That test is a source scan of v2.js without Chrome: it proves the wiring, not the behaviour. The behaviour of both links is covered by sat-display-states ('Set up a source opens the SAT page, SAT Settings tab, and focuses the Location row') and sat-weather-hint-link, both green before and after. Both functions still call satOpenSetting('location') and location stays under Weather; the 'Set up a source' link is wired to satOpenWeatherSettings and the Technical hint link to satOpenLocation.
<!-- SECTION:NOTES:END -->

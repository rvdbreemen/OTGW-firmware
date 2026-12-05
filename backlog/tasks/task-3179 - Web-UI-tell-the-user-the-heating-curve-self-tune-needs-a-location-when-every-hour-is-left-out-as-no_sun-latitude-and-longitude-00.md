---
id: TASK-3179
title: >-
  Web UI: tell the user the heating-curve self-tune needs a location when every
  hour is left out as no_sun (latitude and longitude 0,0)
status: In Progress
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-02T05:16:00Z'
updated_date: '2026-12-02T12:22:00Z'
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
- [ ] #1 In the self-tune card, when the hours left out include no_sun AND satweatherlat and satweatherlon are both 0, a short line says the self-tune needs the location and offers the existing location setting (satOpenWeatherSettings) or the existing detect button; text in plain words, in the i18n packs
- [ ] #2 The hint disappears once a location is set or an external sun elevation is fresh (no no_sun hours in the window); no hint on a unit with a location
- [ ] #3 No firmware, MQTT or REST change (git diff limited to src/OTGW-firmware/data/ web files and their tests); webui test file for the self-tune card covers hint shown / not shown, red before and green after
- [ ] #4 Screenshots before and after with synthetic data (inputs masked), light and dark
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
UX 2026-12-02: implemented per docs/design/task-3179-self-tune-needs-location.md (option A) on fd0dd7c24, one local commit, no push. v2.js: satTuneNeedsLoc(), hint block in satRenderTune, reason text no_loc, re-render on the weather answer; keys sat_tune_needs_loc, sat_tune_needs_loc_manual, sat_tune_r_no_loc (EN only; NL text in the spec). Evidence: node --test tests/webui/sat-tune-progress.test.mjs 14 pass; old v2.js: 12 fail (helper missing); mutant without the hint block: 3 fail. Screenshots (AC4) and NL pack pending.

Review fixes 2026-12-02 (architect 13:30, coordinator 13:36): nl.json now has sat_tune_needs_loc, sat_tune_needs_loc_manual, sat_tune_r_no_loc. de.json and el.json are NOT done: they go through the translate_webui_otgw-firmware skill (sync mode, these 3 keys, glossary, two reviews, editor) when the machine is calm; AC1 stays OPEN until then, no waiver. Deviation from AC1: the hint shows at lat/lon 0,0 with no external sun even when the window holds 0 no_sun hours (a fresh window), because the location is missing either way; AC1 asked for no_sun hours AND 0,0. Side effect: while the hint shows, hours already counted as no_sun are shown as 'no location set' in Last hour and Hours not counted. The plain-HTTP variant has its own key (full sentence). A data-sig style guard (box._tuneSig) skips the redraw when the card is unchanged, so keyboard focus stays on the link. Tests: tests/webui/sat-tune-progress.test.mjs 17 pass; mutant without the sig guard: 1 fail; old v2.js: fails by absence of the helper. Screenshots (AC4) and a behavioural old-vs-new proof still pending.
<!-- SECTION:NOTES:END -->

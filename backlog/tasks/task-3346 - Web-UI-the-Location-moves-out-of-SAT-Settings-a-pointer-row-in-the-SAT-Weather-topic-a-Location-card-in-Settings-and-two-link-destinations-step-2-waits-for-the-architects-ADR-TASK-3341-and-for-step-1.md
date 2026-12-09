---
id: TASK-3346
title: >-
  Web UI: the Location moves out of SAT Settings: a pointer row in the SAT
  Weather topic, a Location card in Settings and two link destinations (step 2,
  waits for the architect's ADR TASK-3341 and for step 1)
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-09T23:26:53Z'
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
- [ ] #1 The Settings category system gets a Location card (design from the architect's ADR for TASK-3341, recommended place in PROPOSAL 13.4): it works on plain HTTP like the dialog, the Settings search finds 'location', the telemetry rounding text moves with it and its heading is the focus target; this step does not ship before the card exists
- [ ] #2 L1 Weather topic, location set: no .srow[data-key=location] and no dialog button in the SAT view, one pointer row built from the existing srow loc-row classes (no new class) with label, the locFmt value, hint and the button 'Open in Settings', Weather count 12, the pointer is not in setDirty and not focus-restored as a field (RED on the step 1 build)
- [ ] #3 L2 states: not set (0, 0) and opted out (ui_locationoptout) show the texts of PROPOSAL 13.2 with the same button, and a change made on the Settings card shows on the next render (RED)
- [ ] #4 L3 two destinations: Set up a source (paused_outside) lands on the SAT Weather topic with satweatherenable focused and the pointer row visible; the Technical hint link and the pointer button land on Settings > Location with the card heading focused; both from the SAT page and from a cold start; satOpenSetting('location') is called nowhere (a grep test) (RED for the hint link target)
- [ ] #5 L4 the four direct locOpenDialog buttons (no-location banner, tune needs a location, Technical Change location, hint Set location) still open the dialog; location-dialog-3227, sat-tune-needs-loc-order-3179 and sat-sun-source-hint stay green (GUARD)
- [ ] #6 L5 texts: tools.sat_geo_link, tools.sat_sun_ha_weather_loc and groups.location_weather say 'Settings › Location' and 'Weather' in en, nl, de and el, the four new keys (sat.loc_ptr_btn and three hints) exist in all four languages via the translate skill, no pack still says 'Location & weather'; docs/MANUAL.md and docs/manuals/en/ch05-sat-thermostat.md are updated by the docs agent (RED)
- [ ] #7 L6 and L7 layout and never empty: the R10 matrix at 320, 375, 390 and 1280 with the pointer row: no overflow, the pointer row at most 100 px high at 320 to 390 and its button fully visible (RED without the defect A fix: 330 px); with latitude and longitude 0 and the weather fetch off the Weather topic still shows 12 setting rows and the pointer in the not-set state (GUARD)
- [ ] #8 The tests that name the row, the link or the card are updated and none is deleted: sat-weather-hint-link, sat-settings-tab-3284, sat-settings-i18n-3284, sat-sun-source-hint, sat-tune-needs-loc-order-3179, sat-settings-locked-when-off, location-dialog-3227, credit-hit-area-3295, each run one file per call
<!-- AC:END -->

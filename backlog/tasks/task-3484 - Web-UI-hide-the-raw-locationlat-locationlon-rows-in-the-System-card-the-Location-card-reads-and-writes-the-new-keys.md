---
id: TASK-3484
title: >-
  Web UI: hide the raw locationlat/locationlon rows in the System card, the
  Location card reads and writes the new keys
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T20:25:10Z'
updated_date: '2026-12-16T20:29:46Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1379000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (2026-12-16, screenshot of the .63 unit): the Settings > System card shows two raw rows 'Locationlat' and 'Locationlon' above the Location card. Cause: firmware TASK-3341 (ecacab6a8) added the keys locationlat/locationlon; v2.js only knows satweatherlat/satweatherlon (SET_META v2.js:4905), so catFor() falls back to 'system' and the generic renderer shows the key name as label. The Location card still reads the old alias names (v2.js:9535, 9556) and only works because the firmware keeps the aliases (ADR-336).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 catFor()/SET_META knows locationlat and locationlon, no raw row shows in the System card
- [ ] #2 Location card, dialog and onboarding step read and write locationlat/locationlon; satweather* only as fallback for older firmware
- [ ] #3 Red-then-green page test: red on the old v2.js, green on the fix
- [ ] #4 Screenshots before and after with synthetic coordinates only
- [ ] #5 Bench on .76 through the bench-tester (rides the next candidate build, LittleFS change only)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Fix in v2.js only: locationlat/locationlon get SET_META rows and SAT_NOT_IN_FORMS entries (no raw System row), and a helper locKey() picks the new key pair when the gateway sent it, else the old satweather pair; locCardOn, locIsSet, locIsUnset, the dialog, locSave and locReadBack use it. Packs nl/de/el get the two labels. Verification: tests/webui/location-keys-3484.test.mjs K1 (no raw row, Location card draws 52.09, 5.12) for key sets both, new, old and K2 (a saved place is POSTed as locationlat then locationlon, or satweatherlat then satweatherlon on old firmware). Red run: OTGW_DATA_DIR pointing at a copy of data/ from abcfb3783 (old v2.js); expected red K1 both and new, K2 both and new; old stays green. Green run: the fix. Neighbours, one file per node --test: location-card-3346, location-dialog-3227, location-save-order-3427, location-optout-save-3427, sat-location-links-3345, i18n-lang, i18n-no-hardcoded. Screenshots with synthetic 52.09, 5.12 only: Settings > System before and after on desktop, and 375 px after. Then evaluate.py --quick, bench on .76 in the next candidate batch.
<!-- SECTION:PLAN:END -->

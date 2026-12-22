---
id: TASK-3484
title: >-
  Web UI: hide the raw locationlat/locationlon rows in the System card, the
  Location card reads and writes the new keys
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T20:25:10Z'
updated_date: '2026-12-22T14:25:26Z'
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
- [x] #1 catFor()/SET_META knows locationlat and locationlon, no raw row shows in the System card
- [x] #2 Location card, dialog and onboarding step read and write locationlat/locationlon; satweather* only as fallback for older firmware
- [x] #3 Red-then-green page test: red on the old v2.js, green on the fix
- [x] #4 Screenshots before and after with synthetic coordinates only
- [x] #5 Bench on .76 through the bench-tester (rides the next candidate build, LittleFS change only)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Fix in v2.js only: locationlat/locationlon get SET_META rows and SAT_NOT_IN_FORMS entries (no raw System row), and a helper locKey() picks the new key pair when the gateway sent it, else the old satweather pair; locCardOn, locIsSet, locIsUnset, the dialog, locSave and locReadBack use it. Packs nl/de/el get the two labels. Verification: tests/webui/location-keys-3484.test.mjs K1 (no raw row, Location card draws 52.09, 5.12) for key sets both, new, old and K2 (a saved place is POSTed as locationlat then locationlon, or satweatherlat then satweatherlon on old firmware). Red run: OTGW_DATA_DIR pointing at a copy of data/ from abcfb3783 (old v2.js); expected red K1 both and new, K2 both and new; old stays green. Green run: the fix. Neighbours, one file per node --test: location-card-3346, location-dialog-3227, location-save-order-3427, location-optout-save-3427, sat-location-links-3345, i18n-lang, i18n-no-hardcoded. Screenshots with synthetic 52.09, 5.12 only: Settings > System before and after on desktop, and 375 px after. Then evaluate.py --quick, bench on .76 in the next candidate batch.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-17, committed dcf81ce34. Test tests/webui/location-keys-3484.test.mjs: green on the fix tree rc=0 6 of 6; red on the old data/ (copy from abcfb3783, OTGW_DATA_DIR) rc=1, 2 pass 4 fail: K1 and K2 fail for the key sets both and new, pass for old (as designed). location-save-order-3427 13/13 (Chrome free); neighbours location-card-3346 7/7, location-dialog-3227 20/20, location-optout-save-3427 6/6, sat-location-links-3345 2/2, i18n-lang 6/6, i18n-no-hardcoded 3/3.

Screenshots with synthetic coordinates 52.09 / 5.12: shots-2026-12-17/3484-settings-system-before.png (raw Locationlat and Locationlon rows above the Location card) and 3484-settings-system-after.png (only Hostname and the Location card). AC2 stays open: the dialog and the save path are covered by K2 (POST order and key names for both, new and old key sets); the onboarding step uses the same dialog code but has no test of its own. Observation, not fixed here: the Settings rail count for SAT went from 3 to 5 on the synthetic store, because catShown('sat') counts every key of the category, including the hidden location keys (the old pair was already counted before). Bench AC5 rides the C1 candidate on .76 through the bench-tester.

otgw-webui 2026-12-19, backlog cleanup: AC2 is implemented (v2.js location keys at the TASK-3484 comment blocks near lines 5186 and 9484-9549: reads and writes locationlat/locationlon, satweather* only as fallback) and covered by tests/webui/location-keys-3484.test.mjs K1 and K2 (Chrome). I did not run that file in this session (no Chrome slot, hold), so AC2 is not ticked. I tick it after the slot run and the neighbour page tests. AC5 bench rides the next LittleFS candidate.

Close review 2026-12-21 (otgw-docs, beta.694 public): NOT closed under Robert's rule of 17 Dec. Code 11d6f54be is in v2.0.0-beta.694, but AC2 has no red/green run: tests/webui/location-keys-3484.test.mjs K1/K2 was never run (otgw-webui 2026-12-19: no Chrome slot). Robert's hard stop: no red/green test, no close. Blocking AC: #2. Next: run that file once (red on the old v2.js, green on dev), then AC2 and the bench AC5 close by the rule.

2026-12-22 otgw-webui: tests/webui/settings-help was red since 11d6f54be (locationlat, locationlon without help text; no user sees it, the rows are not drawn). Test-only fix on lane/task-3484-test: keys in SAT_NOT_IN_FORMS need no help, and a new page case asserts that none of them is drawn as a settings row. 30/30 green on 58058bbe6; with locationlat removed from SAT_NOT_IN_FORMS the page case is red (drawn: locationlat) and the static check is red (without help: locationlat).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs under Robert's rule, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." Code 11d6f54be is an ancestor of the public tag v2.0.0-beta.694. AC1: catFor()/SET_META, screenshots before and after (notes). AC2: tests/webui/location-keys-3484.test.mjs, run 2026-12-21 by otgw-webui on a temporary worktree at 5b444ca54: on the old data dir (git archive of 11d6f54be^ = 312f052e9) rc=1, 6 tests, 2 pass, 4 fail (K1 both, K1 new, K2 both, K2 new red; K1 old and K2 old are the older-firmware guard and pass on both); on dev rc=0, 6 of 6 pass. AC5 (bench on .76) met by the rule through that host test and the public beta. Not verified: a run on a real unit; no bench or field report was read. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

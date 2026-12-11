---
id: TASK-3414
title: >-
  Web UI: satmaxsetpoint row hint '0 or 20 to 80' and refresh the settings model
  after the slider POST
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-11T13:46:09Z'
updated_date: '2026-12-11T15:46:58Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1348000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 14:25 on 2026-12-11 (question 16 of 23, answer batch relayed by the coordinator), picked 'A: beide houden': the max flow setpoint (satmaxsetpoint) keeps both editors, the slider on the SAT page and the row in SAT Settings > System > Boiler data. Found by otgw-ux-designer (line numbers are theirs, to be re-read by the implementer): after a slider POST only the status page refreshes (v2.js:8802), not the settings model behind the row (setData, v2.js:5175), so the row shows an old value, and typing that old value counts as unchanged and does nothing (v2.js:5762). The firmware accepts 0 or 20 to 80 (SATtypes.h:540); a value of 1 to 19 is ignored by the device (settingStuff.ino:925-934) while the UI says saved (v2.js:5819-5827). The hint on the row is the answer to that. No firmware change. 0 sends no SH= any more, the boiler keeps its last value (SATcontrol.ino:394-398, register entry 148), so no button or text may call 0 a reset.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The row 'max flow setpoint' (satmaxsetpoint) in SAT Settings > System > Boiler data shows the hint '0 or 20 to 80' in en, nl, de and el; the slider on the SAT page is unchanged; i18n packs green
- [x] #2 After the slider POST the settings model behind the row is refreshed, so the row shows the value just set; typing a value equal to it counts as unchanged; webui test red on the old code (stale row) and green on the fix, one test file per node --test call
- [x] #3 No text says that 0 resets the boiler value: the hint only states the accepted values
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-webui. FIX in v2.js and the three packs, no firmware change. (1) Hint of the row satmaxsetpoint (SET_META and the English pack, v2.js) now '°C (0 or 20 to 80)'; nl '°C (0 of 20 tot 80)', de '°C (0 oder 20 bis 80)', el '°C (0 ή 20 έως 80)'. The old text '0 = not chosen, default 62 / 50 underfloor' is gone from the hint; that information stays in the (i) help text, which says 0 sends nothing and never calls it a reset. (2) The slider POST of max_setpoint now also calls fetchSettings() (v2.js, next to fetchSatPage), so the settings model behind the SAT Settings row holds the value just set; fetchSettings keeps unsaved edits (keepDirty) and drops a stale answer by its sequence number. The DHW slider (satdhwsetpoint) has the same pattern; it is not part of this task and was left alone.

EVIDENCE. New tests/webui/sat-max-setpoint-3414.test.mjs, 14 tests (11 host on the hint texts of the en pack, SET_META, nl, de, el and the help texts, 3 browser on the real v2.html and v2.js against a fake device with synthetic data). RED on the unchanged code (origin/dev 990569fb7): 13 of 14 fail, the browser ones for the intended reason: 'the row follows the slider (stale row: 48, posts [60], settings GETs 1)' and 'hint on the row: °C (0 = not chosen, default 62 / 50 underfloor)'; the one pass is the help-text check. GREEN on the fix: 14 of 14. A mutant of the fixed v2.js without 'keepDirty = setDirty' is red on the unsaved-edit test (the premise of that test was first vacuous because the fake device had no second row; fixed and asserted). Neighbours one file per call, all exit 0: sat-max-tset 8, sat-settings-tab-3284 10, i18n-lang 6, i18n-no-hardcoded 3, sat-settings-locked-when-off 6, v2-settings-sat-followups 1, settings-fetch-retry 2, sat-rail-layout-3345 2, sat-rail-structure-3345 5, sat-rail-behaviour-3345 7, a11y-structure 12, setting-hints-two-lines 1, sat-max-modulation 7; pytest tests/test_sat_max_tset.py and tests/test_settings_float_roundtrip.py 40 passed; python evaluate.py --quick 111 checks, 104 passed, 0 warnings, 0 failed. Found on the way: sat-max-tset asserts that satPost follows the slider lookup within 400 characters, so the explanation comment sits behind the call, not before it. Logs: OTGW-field-data/webui-3414-2026-12-11/logs/.

NOT VERIFIED: a build and a bench on a unit (no hardware AC; the web UI needs the LittleFS image), the nl, de and el wording by a native reader (the hint is only the numbers and one word for 'or' and 'to'), a real phone.
<!-- SECTION:NOTES:END -->

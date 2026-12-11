---
id: TASK-3414
title: >-
  Web UI: satmaxsetpoint row hint '0 or 20 to 80' and refresh the settings model
  after the slider POST
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-11T13:46:09Z'
updated_date: '2026-12-11T17:04:34Z'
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

2026-12-11 otgw-webui. Restacked banner-only onto origin/dev 5a6d00b8f as 607 (dee510f4d), proof: real diff lines identical per file (task file, i18n nl/de/el, v2.js, sat-max-setpoint-3414.test.mjs), banner lines and version files differ only. Built with TASK-3415 as esp32-combo 2.0.0-beta.608+2cadbad (build.bat exit 0, FAILED 0); image contents read back: slider call with fetchSettings(), hint '0 or 20 to 80', nl/de/el hints by key. Tests on the restacked tip: sat-max-setpoint-3414 14 of 14. Bench request (hint text, slider then row, restore) sent to the coordinator: OTGW-field-data/webui-3414-2026-12-11/bench-request-3414-3415.md. Not pushed; waits for the bench result and the coordinator's slot.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
TASK-3414 Done, 2026-12-11, otgw-webui. Web UI only: data/v2.js and the i18n packs nl, de, el; no firmware change. Built and benched together with TASK-3415 as 2.0.0-beta.608+2cadbad (stack: origin/dev 5a6d00b8f + dee510f4d for this task + 2cadbadc0 for TASK-3415). The pushed src and i18n are identical to the built ones (git diff 2cadbadc0 HEAD -- src i18n: 0 lines, shown before the push). Bench ledger: OTGW-field-data/_builds/2.0.0-beta.608+2cadbad.md (bench-tester lines: flash, check 1, check 2, restore); evidence under OTGW-field-data/bench-76/2026-12-11_608_2cadbad_3414_3415*/.

AC1 hint '0 or 20 to 80': own tests, tests/webui/sat-max-setpoint-3414.test.mjs (14 tests): the hint of the row in the English page (SET_META and the English pack), nl, de and el, each states the accepted values, starts with the unit, contains no default or reset word; red on origin/dev 13 of 14 (log webui-3414-2026-12-11/logs/red-on-origin-dev.txt), green 14 of 14, and green again on the restacked tip. Hardware (bench-tester, .76, n=2 runs): the English hint reads exactly '°C (0 or 20 to 80)'. The nl, de and el hints are covered by the tests only; the bench-tester did not look at the nl hint and did not read the de and el texts.
AC2 the row follows the slider: own browser test against a fake device (the test sends the input and change events of the slider; it does not drive a real pointer): red on the old code (stale row 48 after a POST of 60, one settings GET), green on the fix; an unsaved edit in another row survives the refresh (a mutant without keepDirty goes red). Hardware: after the POST the row showed 60 after 390 and 369 ms without a reload (n=2), typing the old value was a change, typing 60 was not, restore through the row plus Save back to 0.0.
AC3 no text calls 0 a reset: tests on hint and help texts of en, nl, de, el (no reset or default word in the hint, help texts keep their own wording).
Gates: python evaluate.py --quick on the restacked tip 112 checks, 0 failed; neighbours one file per call, all green (sat-max-tset 8, sat-settings-tab-3284 10, sat-settings-locked-when-off 6, sat-rail-structure-3345 5, sat-rail-behaviour-3345 7, hscroll-and-rail-2960 4, setting-hints-two-lines 1, v2-settings-dirty-survives-refetch 1, i18n-lang 6, i18n-no-hardcoded 3, a11y-structure 12).

NOT VERIFIED, with the bench-tester's limits: (1) the pointer release (mouse or finger up, then POST) was not shown on the unit: in his headless drag the thumb ended at 61 and releasing gave no POST; one arrow key to 60 gave the only POST. My own browser tests do not cover it either: they dispatch the change event. I tried real mouse events (CDP Input.dispatchMouseEvent) against the fake page, but the pointer never reached the slider (the point hit the main element), I did not resolve that and dropped the attempt (diff kept in my scratch folder). The 'change' handler is the standard one, but until someone releases a real pointer on a real slider and sees the POST, this path is unproven. (2) nl hint not looked at on the unit, de and el texts not read. (3) No real phone. (4) OTGW32 only (n=2 runs of check 1); the Classic is not covered. (5) The slider range was seen as 20 to 80 once and 20 to 90 twice; a side note from boiler limits (MsgID 49), not part of this check. (6) The DHW slider has the same stale-row pattern; out of scope, left alone.
<!-- SECTION:FINAL_SUMMARY:END -->

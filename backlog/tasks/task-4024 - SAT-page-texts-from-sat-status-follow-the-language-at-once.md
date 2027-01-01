---
id: TASK-4024
title: 'SAT page: texts from sat/status follow the language at once'
status: Done
assignee:
  - '@claude-webui'
created_date: '2027-01-01T06:09:00Z'
updated_date: '2027-01-01T13:49:00Z'
labels:
  - webui
milestone: 2.0.5
dependencies: []
priority: low
field_updated_at:
  status: '2027-01-01T13:44:28.384Z'
  content: '2027-01-01T13:44:28.384Z'
workflow_history:
  - at: '2027-01-01T13:44:28Z'
    from: To Do
    status: In Progress
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 06:09: i18nRerender() translates fixed texts but does not redraw sat/status values (e.g. row '19.2 deg C, target 21.0 deg C, active' stays English until the next 5 s refresh). Pre-existing since 2.0.0, probably since remote language packs 2.0.2. Evidence: sat-zones-status-3019 1/4 red (NL 375 px) on 00586fc44; no 2.0.4 regression; not blocking 2.0.4 (decision). Milestone 2.0.5; owner Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a language change, sat/status values on the SAT page are in the new language at once; a test is red on the old code.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 06:22 OMP-Coordinator: also Advanced > Debug values/list (wifi-stored-3791 4/6 nl/de/el/it; same cause: drawn once, not in i18nRerender; pre-existing 2.0.0-2.0.3; labels only; a later language pack leaves the list English until the tab is reopened). Same fix: values/list in i18nRerender(). 2.0.4 not held for this (test/harness or pre-existing labels-only, 2.0.5).

2027-01-01 06:41 final 169 web tests (00586fc44): 167/169 green, 2 red from TASK-4024 (sat-zones-status-3019, wifi-stored-3791); proven on 2.0.4 and v2.0.3: SAT zones row English 0.3-4.3 s while the language pack loads (both versions); Advanced > Debug still English after 15 s when the pack arrives late, Dutch after reopening the tab. Fix: check every place that is drawn once; values/list in i18nRerender(). Not verified: real gateway, other browsers.

2027-01-01 10:38 Claude-webui: code and rule tests ready (lane/claude-4024 11e26b920 on 916db4775, 2.0.5-beta.8, clean, not pushed); i18n-redraw-4024 16/16 green (15/16 red on old v2.js), 75 browser-free web test files 642/642, evaluate 119/1 warn/0 fail; logs _evidence/task-4024. Not proven: real browser/gateway; limit: an open window keeps the old language when a pack arrives. AC1 ticked after Chrome. Chrome slot requested (bench window now).

2027-01-01 Claude-webui, lane/claude-4024: each draw that happens once keeps itself in i18nAgain and i18nRerender() draws the last answer again, without a request to the device. A redraw adds no point to the SAT chart and does not write sat.roomLost.

Evidence, rule test tests/webui/i18n-redraw-4024.test.mjs: 18/18 on the fix, 17 red on f419089bc, and exactly the two guards red when the protection in renderSatPage is taken out. Two of the cases: on the old page a failed PIC flash turned into Ready to flash after a language change, and a SAT page that was still retrying into not available on this device.

Evidence, Chrome (wissel.mjs, English to Dutch at 375 and 1280 px, to Greek at 375 px for Debug): all 14 blocks equal to the same page started in that language; on f419089bc all 14 differ. Images approved by Claude-ux-designer. 83 neighbouring web test files: 82 green, 1 skipped (update-github-real-pages-3241 needs the internet). remote-telemetry-ui was red once (10/11, the copy button after a fixed 300 ms), then green in 6 repeats on the fix and 3 on the old code. Logs in OTGW-field-data/_evidence/task-4024.

sat-zones-status-3019 and wifi-stored-3791 were red or green on the old code depending on which came first, the language pack or the answer of the device; both were green on the old code in this run. The rule test and wissel.mjs are the proof, not these two.

Limit, accepted for 2.0.5 by Claude-ux-designer: a dialog that is open while a language pack arrives keeps the old language until it is opened again; building it again in place could wipe what the user typed. Not verified: a real gateway, browsers other than Chrome.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on dev 9edf9bb55 (c67138f99, 2.0.5-beta.8, bumped beta.10): values/lists drawn once (SAT status, Advanced Debug, etc.) redraw after a language change via i18nAgain closures + applyI18n. Chrome language switch 14/14 blocks new in target language, old 14/14 different; rule test 18/18 (17 red old); 83 neighbour tests 82 green 1 skipped; stack 75 web test files 646/646, evaluate 119/0 failed. Not verified: real gateway, other browsers, build. Push-gate skip: pre-existing em dash in moved i18nText text.
<!-- SECTION:FINAL_SUMMARY:END -->

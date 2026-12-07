---
id: TASK-3326
title: >-
  Three web UI tests are red on origin/dev since the SAT Settings tab
  (TASK-3284): sat-hot-water-one-card, sat-one-margin-3151,
  sat-target-not-in-settings still look for SAT_L2/SAT_L3 and a 'Curve' group in
  v2.js
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-07T20:00:51Z'
updated_date: '2026-12-07T20:23:17Z'
labels:
  - webui
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1293000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in the TASK-3321 sweep (2026-12-07, tests/webui one file per run): these three fail identically on origin/dev 51e28326e and on the no-fix commit b7ab0c330, so they are not caused by TASK-3321. Causes read from the failure logs: sat-hot-water-one-card and sat-target-not-in-settings assert 'SAT_L2 / SAT_L3 not found'; sat-one-margin-3151 matches the regexp /\['Curve', \[[^\]]*'satpwmswitchmargin'\]\]/ against v2.js. TASK-3284 (90b748952) replaced the SAT_L2/SAT_L3 groups with SAT_BANDS (4 bands, 14 cards). Fix is test-only: point each test at SAT_BANDS and the real card names (tests/webui/sat-settings-tab-3284.test.mjs CARDS holds the map). The fourth red file of the sweep, v2-undefined-names, fails only because the npm module acorn is missing (npm ci --prefix tests/webui), an environment gap, not a code defect; checked separately.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Each of the three tests passes on the current origin/dev v2.js and goes red when its target is removed (a hot-water setting repeated in a second group, satpwmswitchmargin removed from its card, sattargettemp added as a form row), run one file at a time
- [x] #2 No change to v2.js, v2.html or any firmware file; the tests read the real v2.js
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Regression intent kept, only the 3284 relayout followed (no loosening). hot-water-one-card: the three hot-water keys appear in no SAT_BANDS group and stay in SAT_NOT_IN_FORMS. one-margin-3151: satovershootmargin gone everywhere, satpwmswitchmargin sits in a card (old 'Curve' group is now 'Burner cycling (PWM)'). target-not-in-settings: sattargettemp in no SAT_BANDS group, in SAT_NOT_IN_FORMS, Home dial endpoint kept. Evidence 2026-12-07, one file per run, origin/dev b33b8f5a4: GREEN on real v2.js: hot-water 3/3, one-margin 6/6, target 3/3. RED on six mutants of v2.js via OTGW_V2_JS (sat-one-margin now honours it too): satdhwsetpoint added to Extras group -> 'still in a SAT settings group'; satdhwsetpoint removed from SAT_NOT_IN_FORMS -> 'not in SAT_NOT_IN_FORMS'; satpwmswitchmargin removed from its card -> regexp no match; satovershootmargin string re-added -> strict-equal fails; sattargettemp added to Extras -> 'still in a SAT settings group'; sattargettemp removed from SAT_NOT_IN_FORMS -> 'not in SAT_NOT_IN_FORMS'. Fourth red v2-undefined-names: environment only; npm ci --prefix tests/webui (acorn 8.19.0, eslint-scope 9.1.2) then 2/2 green on current v2.js. NOT verified: other tests/webui files (not re-swept here), no device.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
2026-12-07 otgw-webui. Pushed 285eacd62 on origin/dev: three tests + task file only; no v2.js, no firmware, no bump. Intent kept, only the TASK-3284 relayout followed (SAT_L2/SAT_L3 -> SAT_BANDS; 'Curve' group -> 'Burner cycling (PWM)' card). Per test, one file per run, against v2.js of origin/dev: sat-hot-water-one-card GREEN 3/3 (was red: SAT_L2 / SAT_L3 not found); sat-one-margin-3151 GREEN 6/6 (was red: Curve regexp no match); sat-target-not-in-settings GREEN 3/3 (was red: SAT_L2 / SAT_L3 not found). RED on six mutants of v2.js via OTGW_V2_JS, each with the expected AssertionError: (1) satdhwsetpoint added to a second group -> hot-water-one-card 'still in a SAT settings group'; (2) satdhwsetpoint removed from SAT_NOT_IN_FORMS -> hot-water-one-card 'not in SAT_NOT_IN_FORMS'; (3) satpwmswitchmargin removed from its card -> one-margin-3151 regexp no match; (4) satovershootmargin string re-added -> one-margin-3151 strict-equal fails; (5) sattargettemp added as a form row -> target-not-in-settings 'still in a SAT settings group'; (6) sattargettemp removed from SAT_NOT_IN_FORMS -> target-not-in-settings 'not in SAT_NOT_IN_FORMS'. sat-one-margin-3151 now honours OTGW_V2_JS too. v2-undefined-names was red only for missing acorn (environment); after npm ci --prefix tests/webui (acorn 8.19.0, eslint-scope 9.1.2) it is 2/2 green on the current v2.js. evaluate.py --quick: Passed 104, Warnings 0, Failed 0. NOT tested: the rest of tests/webui (not re-swept), no device.
<!-- SECTION:FINAL_SUMMARY:END -->

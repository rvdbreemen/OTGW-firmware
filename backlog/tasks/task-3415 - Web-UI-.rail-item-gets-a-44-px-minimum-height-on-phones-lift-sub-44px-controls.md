---
id: TASK-3415
title: >-
  Web UI: .rail-item gets a 44 px minimum height on phones (lift sub-44px
  controls)
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-11T13:46:40Z'
updated_date: '2026-12-11T16:02:50Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1349000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 14:25 on 2026-12-11 (question 17 of 23, answer batch relayed by the coordinator), picked 'A: .rail-item naar 44 px'. Low priority. Found by otgw-ux-designer (line numbers are theirs, to be re-read by the implementer): .rail-item has padding 9px 13px and no min-height up to 899 px (v2.css:567-573), about 36 px high in the mockup; the 44 px lists at v2.css:688 and :935 apply up to 719 px and do not name it; the project rule is 'lift sub-44px controls' (v2.css:686). WCAG 2.5.8 asks 24 px, which it meets. The same class builds the SAT rail (v2.js:5518) and the Settings rail (v2.js:5293). Option A: add .rail-item to the 719 px list. Expected effect (arithmetic in the question, not rendered): the SAT rail of 3 rows about 24 px higher, of 4 rows (nl, 320 px) about 32 px; the layout budgets 138 and 180 px (sat-rail-layout-3345.test.mjs:51) become about 162 and 212 px; the Settings rail (a scroll row) 8 px higher; tablets of 720 to 899 px stay 36 px. Related: TASK-3345.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A layout test on the real v2.css fails at the old height (about 36 px) and passes with .rail-item in the 719 px list that lifts sub-44px controls; red first, then green, both runs quoted
- [x] #2 The SAT rail layout budgets (138 and 180 px in sat-rail-layout-3345.test.mjs) are updated to the measured new heights; the Settings rail scroll row and tablets of 720 to 899 px keep their behaviour
- [x] #3 Webui tests run one file per node --test call; layout and i18n tests green; screenshot at 375 px before and after with synthetic data
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-webui. FIX: one selector added to the max-width:719px 'lift sub-44px controls' list in v2.css, .rail-item{min-height:44px}. No JS, i18n or firmware change. From 720 px the items keep their 36 px (tablets 720 to 899 px unchanged).

EVIDENCE. New tests/webui/rail-item-44px-3415.test.mjs, 2 tests, measures every rail item with getBoundingClientRect at 320, 375, 719 (at least 44) and 720, 899, 1280 (under 44, at least 30) on the SAT Settings rail (6 items) and on the Settings page rail, no horizontal overflow. RED on a copy of the old data dir (OTGW_DATA_DIR): 'every rail item is at least 44 px high, 320 px: [36,36,36,36,36,36]' and '[36,36]' for the Settings rail. GREEN on the fix: 2 of 2. Measured on the fix at 320 and 375 px in en, nl, de, el: SAT rail 162 px high (before 138), six items of 44 px, no clipped label; Settings rail items 44 px (before 36). sat-rail-layout-3345.test.mjs: the existing test went red at the old budget on the fix ('the wrapped rail is at most 138 px high ... railH 162'); budgets updated to 162 (180 became 212, as the task predicted; measured 162 also at 320 px in every language, so 212 is headroom for a wrapping label, not a measured value) and the minimum pill height from 36 to 44; green after: 2 of 2.

Neighbours one file per call, all exit 0: sat-rail-structure-3345 5, sat-rail-behaviour-3345 7, hscroll-and-rail-2960 4, heading-levels-and-rail-focus-2997 3, a11y-structure 12, sat-location-row-phone-3345 1, sat-moved-card-3345 4, remote-telemetry-card-phone-3225 6, v2-navigation 1, settings-reboot-badge 1, contrast-tokens 5, theme-toggle-labels 4, v2-settings-dirty-survives-refetch 1, help-popover-real-page-3058 6, location-dialog-3227 20. python evaluate.py --quick 111 checks, 0 failed. Screenshots at 375 px (synthetic data): OTGW-field-data/webui-3415-2026-12-11/shots/{before,after}-sat-rail-375.png and {before,after}-settings-rail-375.png. NOT VERIFIED: a real phone, a build and a bench (no hardware AC, the web UI needs the LittleFS image), the el/de/nl pages beyond the SAT rail height measurement.
<!-- SECTION:NOTES:END -->

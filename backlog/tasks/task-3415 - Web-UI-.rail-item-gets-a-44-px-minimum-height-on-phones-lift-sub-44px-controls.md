---
id: TASK-3415
title: >-
  Web UI: .rail-item gets a 44 px minimum height on phones (lift sub-44px
  controls)
status: To Do
assignee: []
created_date: '2026-12-11T13:46:40Z'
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
- [ ] #1 A layout test on the real v2.css fails at the old height (about 36 px) and passes with .rail-item in the 719 px list that lifts sub-44px controls; red first, then green, both runs quoted
- [ ] #2 The SAT rail layout budgets (138 and 180 px in sat-rail-layout-3345.test.mjs) are updated to the measured new heights; the Settings rail scroll row and tablets of 720 to 899 px keep their behaviour
- [ ] #3 Webui tests run one file per node --test call; layout and i18n tests green; screenshot at 375 px before and after with synthetic data
<!-- AC:END -->

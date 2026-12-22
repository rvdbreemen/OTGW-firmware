---
id: TASK-3297
title: Native review of the four self-tune reason texts in nl, de and el
status: To Do
assignee: []
created_date: '2026-12-07T00:01:44Z'
updated_date: '2026-12-22T12:00:19Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1271000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3238 added four web UI texts for the self-tune reasons (sat_tune_r_few_parts, sat_tune_r_parts_disagree, sat_tune_r_pending, sat_tune_r_no_clock_legacy) in nl, de and el. They were written by the developer and checked only by the i18n key tests. A native reader of each language checks the wording in the SAT self-tune progress line.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A native reader of Dutch confirms or corrects the four texts in nl.json
- [ ] #2 A native reader of German confirms or corrects the four texts in de.json
- [ ] #3 A native reader of Greek confirms or corrects the four texts in el.json
- [ ] #4 Corrections are applied and tests/webui/sat-tune-progress.test.mjs stays green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

---
id: TASK-3295
title: >-
  Web UI: credit links in the location dialog and SAT credit line get a 44 px
  touch target
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-06T23:32:58Z'
labels:
  - webui
dependencies: []
ordinal: 1258000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3249 AC4 (Robert 2026-12-06: enlarge the credit link). 3249 fixed .wx-credit a with padding-block 16px and margin-block -16px (1d658af23). The links in .loc-credit a and .sat-credit a still have padding-block 4px. Design the same no-shift form with evidence.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Location dialog credit links and .sat-credit links are at least 44 px high as a touch target without moving the layout; test red on old CSS, green on the fix
- [ ] #2 Widths 320 and 375 px light and dark: no horizontal scroll, no neighbouring control under the padded box; screenshots with synthetic data
<!-- AC:END -->

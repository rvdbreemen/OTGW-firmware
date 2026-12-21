---
id: TASK-3638
title: >-
  evaluate.py --quick runs tests/test_progmem_assets_deflated.py so a stale
  generated PROGMEM header is caught
status: To Do
assignee: []
created_date: '2026-12-21T11:43:45Z'
labels:
  - tooling
  - tests
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3630000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Commit 67f86848f (TASK-3581) changed src/OTGW-firmware/settingsHelp.h without the regenerated settingsHelpGz.h; the beta.694 build regenerated it (help JSON 19893 to 20050 bytes) and left the tree dirty. Coordinator order 2026-12-21: add tests/test_progmem_assets_deflated.py to the quick gate. Check first that this test file exists and that it goes red on that stale header.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The quick gate runs the test and goes red on a planted stale generated header (source changed, header not regenerated); green on dev
- [ ] #2 evaluate.py --quick stays under its current run time plus a few seconds
<!-- AC:END -->

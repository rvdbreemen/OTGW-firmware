---
id: TASK-3638
title: >-
  evaluate.py --quick runs tests/test_progmem_assets_deflated.py so a stale
  generated PROGMEM header is caught
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T11:43:45Z'
updated_date: '2026-12-21T11:55:43Z'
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
- [x] #1 The quick gate runs the test and goes red on a planted stale generated header (source changed, header not regenerated); green on dev
- [x] #2 evaluate.py --quick stays under its current run time plus a few seconds
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented 2026-12-21 by otgw-docs: evaluate.py check_generated_headers_current() in the quick part of evaluate_all(). It compares the array contents of the committed settingsHelpGz.h and otgwSimulationFixtureZ.h with scripts/webui_pages.asset_headers() (same comparison as tests/test_progmem_assets_deflated.py test_2, TASK-3020), one result on pass and on fail. A first version ran the unittest file as a subprocess; on a stale header unittest's diff of two 20 KB byte strings ran past 120 s, so the check compares directly.

Evidence. New tests/test_evaluate_generated_headers.py on a copy of the repo parts: RED on the old evaluate.py 3 of 3 (2 errors no such method, 1 fail not in quick); GREEN 3 passed in 5.5 s. Real defect: the check on git archive of 67f86848f gives FAIL 'settingsHelpGz.h stale: its source changed without a regenerate'; on dev HEAD PASS. Mutants: stale list never filled -> 1 failed; not called in quick -> 1 failed; evaluate.py restored byte for byte (cmp). python evaluate.py --quick: Total Checks 117, Failed 0.

AC2 timing, evaluate.py --quick run twice each from Python: old 9.89 s and 10.05 s, new 9.36 s and 9.74 s; the difference is inside the noise, so the added check costs well under a second. Not run: the 200-commit false-positive run (the check reads the tree, not commits; dev HEAD PASS is the false-positive check for the current tree).
<!-- SECTION:NOTES:END -->

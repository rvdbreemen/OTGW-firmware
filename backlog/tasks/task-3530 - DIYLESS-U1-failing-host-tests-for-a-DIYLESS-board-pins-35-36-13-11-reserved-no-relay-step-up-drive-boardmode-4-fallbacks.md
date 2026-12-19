---
id: TASK-3530
title: >-
  DIYLESS U1: failing host tests for a DIYLESS board (pins 35/36/13/11 reserved,
  no relay/step-up drive, boardmode 4 fallbacks)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T23:21:47Z'
updated_date: '2026-12-18T00:32:22Z'
labels:
  - combo
  - hardware
dependencies: []
priority: high
ordinal: 1453000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-357 Decision 1-4 and Decision Contract. Tests first: they fail on current dev and pass after U2/U3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 New host tests fail on current dev with the reason named, run via python scripts/run_tests.py
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red baseline on 298d082 (dev content 9dd2475 + docs only), python scripts/run_tests.py test_board_profile_diyless: 8 tests, 6 failures, controls green. Reasons: DIYLESS map falls through to the OTGW32 pin list (35/36 free, 21/1/6/7/10/12 refused); boardmode 4 resolves to map 0 (eMode OT-Direct) or 1 (unknown); initOTDirect writes M/W 47; enableStepUp writes M/W 10; header has no COMBO_MAP_DIYLESS_S3MINI = 3. Boardmode 4 fallback to Classic (PIC answers / not a LOLIN FH4R2) moved to TASK-3524 because it needs the eFuse module kind (TASK-3529).

2026-12-17: renumbered from TASK-3522 (branch claude/modest-ramanujan-njefug) to TASK-3530, because dev created its own TASK-3522 while this branch was open. Commits before this one name the old id. ADR-354 (DIYLESS) is now ADR-357 for the same reason.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC#1 (new host tests fail on dev with the reason named): red baseline on 298d082, test_board_profile_diyless 8 tests, 6 failures with reasons recorded in the notes. Same tests green on the fix: python scripts/run_tests.py test_board_profile_diyless on 94666df (2026-12-18): PASS, 8 tests. The boardmode 4 fallback to Classic moved to TASK-3524.
<!-- SECTION:FINAL_SUMMARY:END -->

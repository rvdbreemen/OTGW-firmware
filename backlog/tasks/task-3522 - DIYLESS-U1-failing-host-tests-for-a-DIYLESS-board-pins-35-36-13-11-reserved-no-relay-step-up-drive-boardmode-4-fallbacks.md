---
id: TASK-3522
title: >-
  DIYLESS U1: failing host tests for a DIYLESS board (pins 35/36/13/11 reserved,
  no relay/step-up drive, boardmode 4 fallbacks)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-17T21:53:38Z'
updated_date: '2026-12-17T21:59:48Z'
labels:
  - combo
  - hardware
dependencies: []
priority: high
ordinal: 1445000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-354 Decision 1-4 and Decision Contract. Tests first: they fail on current dev and pass after U2/U3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 New host tests fail on current dev with the reason named, run via python scripts/run_tests.py
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red baseline on 298d082 (dev content 9dd2475 + docs only), python scripts/run_tests.py test_board_profile_diyless: 8 tests, 6 failures, controls green. Reasons: DIYLESS map falls through to the OTGW32 pin list (35/36 free, 21/1/6/7/10/12 refused); boardmode 4 resolves to map 0 (eMode OT-Direct) or 1 (unknown); initOTDirect writes M/W 47; enableStepUp writes M/W 10; header has no COMBO_MAP_DIYLESS_S3MINI = 3. Boardmode 4 fallback to Classic (PIC answers / not a LOLIN FH4R2) moved to TASK-3524 because it needs the eFuse module kind (TASK-3521).
<!-- SECTION:NOTES:END -->

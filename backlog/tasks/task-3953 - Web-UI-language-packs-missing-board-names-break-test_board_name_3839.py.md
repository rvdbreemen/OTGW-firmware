---
id: TASK-3953
title: 'Web UI language packs: missing board names break test_board_name_3839.py'
status: Done
assignee:
  - '@claude-webui'
created_date: '2026-12-30 13:01'
updated_date: '2026-12-31T07:51:00Z'
labels:
  - bug
  - webui
  - i18n
  - tests
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
test_board_name_3839.py fails on clean dev (3f6dcf95f) because the new language packs from TASK-3933 (bg.json and possibly more) miss the board names 'Original OTGW (LOLIN S3 Mini)' and '(LOLIN S3 Mini Pro)' (noted by Claude-webui). Fill in the missing board names in the packs and make the test green. Owner: Claude-webui after TASK-3949.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The missing board names are present in every new language pack that lacks them (bg.json at least; check all 17 new packs).
- [x] #2 test_board_name_3839.py is green on dev; evaluate.py --quick green.
- [x] #3 Remote packs stay remote; image size unchanged.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:38 assigned to Claude-webui (after TASK-3914); milestone 2.1.0.

2026-12-31 07:48 verified by Claude-webui: already done in 2.0.2 (board names). Closed.

2026-12-31 07:48 verified by Claude-webui: already done in 2.0.2 (TASK-3958 f42941b45; board names 'Original OTGW' in every pack). Closed.
<!-- SECTION:NOTES:END -->

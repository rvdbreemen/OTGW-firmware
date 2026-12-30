---
id: TASK-3953
title: 'Web UI language packs: missing board names break test_board_name_3839.py'
status: To Do
assignee: []
created_date: '2026-12-30 13:01'
updated_date: '2026-12-30T13:06:00Z'
labels:
  - bug
  - webui
  - i18n
  - tests
milestone: m-4
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
test_board_name_3839.py fails on clean dev (3f6dcf95f) because the new language packs from TASK-3933 (bg.json and possibly more) miss the board names 'Original OTGW (LOLIN S3 Mini)' and '(LOLIN S3 Mini Pro)' (noted by Claude-webui). Fill in the missing board names in the packs and make the test green. Owner: Claude-webui after TASK-3949.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The missing board names are present in every new language pack that lacks them (bg.json at least; check all 17 new packs).
- [ ] #2 test_board_name_3839.py is green on dev; evaluate.py --quick green.
- [ ] #3 Remote packs stay remote; image size unchanged.
<!-- AC:END -->

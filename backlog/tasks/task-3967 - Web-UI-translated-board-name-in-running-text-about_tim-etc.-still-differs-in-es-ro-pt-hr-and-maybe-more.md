---
id: TASK-3967
title: >-
  Web UI: translated board name in running text (about_tim etc.) still differs
  in es, ro, pt, hr and maybe more
status: Done
assignee:
  - '@claude-webui'
created_date: '2026-12-30 15:03'
updated_date: '2026-12-31T07:52:00Z'
labels:
  - i18n
  - bug
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3953 translated the board name in the language packs (bg/cs/es/fi/hu/lv/mt/pt/ro/sl), but the board name in running text (about_tim etc.) is still translated in e.g. es, ro, pt and hr. Find all languages and make it consistent. Owner: Claude-docs or Claude-webui (whichever has room after current tasks).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 All languages use the same board-name wording in running text (about_tim etc.) as in the board choices; i18n tests green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:38 assigned to Claude-webui (after TASK-3914); milestone 2.1.0.

2026-12-31 07:48 verified by Claude-webui: already done in 2.0.2. Closed.

2026-12-31 07:48 verified by Claude-webui: already done in 2.0.2 (TASK-3958 f42941b45; board names 'Original OTGW' in every pack). Closed.
<!-- SECTION:NOTES:END -->

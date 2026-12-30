---
id: TASK-3958
title: >-
  Web UI: two ambiguous English source strings (h_set.diag_ph and
  tools.sat_tune_r_diag_event) corrected with all 22 language packs
status: To Do
assignee: []
created_date: '2026-12-30 13:56'
updated_date: '2026-12-30T13:56:00Z'
labels:
  - webui
  - i18n
milestone: m-4
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Claude-docs found two ambiguous English source texts in v2.js/v2.html: h_set.diag_ph should be '(empty Enter ends a running test)' instead of 'leaves' (es and pt currently say the opposite), and tools.sat_tune_r_diag_event should be 'burner did not ignite, or heating failed'. Code check by Claude-docs: an empty Enter sends CR and the PIC aborts the test; satDiagEventsStep covers 180 s no flame / 15 min max below 0.5 C. Changes the English UI string, all 22 language packs and needs a prerelease bump. Owner: Claude-webui after TASK-3955; the exact change was sent by Claude-docs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 h_set.diag_ph and tools.sat_tune_r_diag_event use the corrected English wording in v2.js/v2.html.
- [ ] #2 All 22 language packs carry the corresponding corrected texts.
- [ ] #3 Tests (i18n-lang, placeholders, remote-packs) and evaluate.py --quick green; image size unchanged (remote packs).
<!-- AC:END -->

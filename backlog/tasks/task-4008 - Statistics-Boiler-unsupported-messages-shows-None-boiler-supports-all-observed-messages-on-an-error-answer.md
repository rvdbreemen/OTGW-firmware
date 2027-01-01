---
id: TASK-4008
title: >-
  Statistics 'Boiler unsupported messages' shows 'None: boiler supports all
  observed messages' on an error answer
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-31T17:33:00Z'
updated_date: '2027-01-01T18:23:19Z'
field_updated_at:
  content: '2027-01-01T18:23:19.520Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: low
workflow_history:
  - at: '2027-01-01T18:23:19Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-webui 2026-12-31 (same bug as TASK-4006): on an error answer the list 'Boiler unsupported messages' says 'None: boiler supports all observed messages'. Out of scope of TASK-4006. Milestone 2.0.5. Owner candidate Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An error answer keeps the rows/says the answer is unknown instead of claiming none are unsupported.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 16:13 claimed by Claude-webui (lane/claude-4008, wt-claude-4018; code during bench window, tests after bench klaar).

2027-01-01 16:18 Claude-webui: code written in lane/claude-4008 (wt-claude-4018, on dev 9f2cf2281), not tested/committed yet; test slot (flash tests + browser-free web tests) after bench klaar (~19:20), then commit + landing.

2027-01-01 Claude-webui, lane/claude-4008: the page keeps the last list the gateway gave. An error answer, a broken connection or an answer without the two lists keeps those rows; without a list yet it says Unknown (existing text, in all packs).

Evidence: tests/webui/statistics-boiler-unsupported-4008.test.mjs 5/5 on the fix, 3 of 5 red on the old v2.js. All 76 browser-free web test files: 651/651. evaluate.py --quick: exit 0. Logs in OTGW-field-data/_evidence/task-4008. Read-only review by Claude-webui2: approved, no blocking points.

Not verified: a real gateway, a real browser.
<!-- SECTION:NOTES:END -->

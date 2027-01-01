---
id: TASK-4008
title: >-
  Statistics 'Boiler unsupported messages' shows 'None: boiler supports all
  observed messages' on an error answer
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-31 17:33'
updated_date: '2027-01-01T16:19:00Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-webui 2026-12-31 (same bug as TASK-4006): on an error answer the list 'Boiler unsupported messages' says 'None: boiler supports all observed messages'. Out of scope of TASK-4006. Milestone 2.0.5. Owner candidate Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An error answer keeps the rows/says the answer is unknown instead of claiming none are unsupported.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 16:13 claimed by Claude-webui (lane/claude-4008, wt-claude-4018; code during bench window, tests after bench klaar).

2027-01-01 16:18 Claude-webui: code written in lane/claude-4008 (wt-claude-4018, on dev 9f2cf2281), not tested/committed yet; test slot (flash tests + browser-free web tests) after bench klaar (~19:20), then commit + landing.
<!-- SECTION:NOTES:END -->

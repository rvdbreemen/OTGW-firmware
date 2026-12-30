---
id: TASK-3977
title: >-
  Web UI test header-chip-tap-3623 'the popover closes when its chip goes away'
  is flaky (25 s timeout on an 18-28 s step)
status: To Do
assignee: []
created_date: '2026-12-30 18:27'
updated_date: '2026-12-30T18:27:00Z'
labels:
  - webui
  - tests
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Test header-chip-tap-3623 'the popover closes when its chip goes away' is flaky: it waits 25 s for something that takes 18-28 s; it fails also on the page from before TASK-3955 (noted by Claude-webui; 3 of 3 green when it succeeds). Not for 2.0.2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 header-chip-tap-3623 passes reliably (repeat runs) by increasing the timeout or making the wait deterministic; evaluate.py --quick green.
<!-- AC:END -->

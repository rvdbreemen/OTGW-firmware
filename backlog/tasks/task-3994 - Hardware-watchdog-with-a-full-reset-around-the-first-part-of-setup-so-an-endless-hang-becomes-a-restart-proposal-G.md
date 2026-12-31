---
id: TASK-3994
title: >-
  Hardware watchdog with a full reset around the first part of setup(), so an
  endless hang becomes a restart (proposal G)
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2026-12-31 07:10'
updated_date: '2026-12-31T07:12:00Z'
labels:
  - boot
milestone: 2.1.0
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposal G (OMP-Coordinator 2026-12-31, TASK-3719 follow-up): put the hardware watchdog with a full reset around the first part of setup(), so that an endless hang becomes a restart, also after a crash. It touches the start of every board. Design first, review by Claude-architect, then implementation. Assigned to Claude-dev-2 (after TASK-3979/2.0.5). Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design (ADR or task note) reviewed by Claude-architect before implementation.
- [ ] #2 Watchdog covers the first part of setup() on every board; an endless hang resets the board.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:12 before code: a Proposed ADR that Robert accepts + review by Claude-architect. Six conditions from the architect: fixed 30 s window idea; reset reason 0x10 does not re-arm; OTA-RTC risk; safeboot; a safety net next to TASK-3709; measure the slowest good start on .63/.76. The ADR only after the .63 test if the hang reproduces. TASK-3719 stays separate and keeps running.
<!-- SECTION:NOTES:END -->

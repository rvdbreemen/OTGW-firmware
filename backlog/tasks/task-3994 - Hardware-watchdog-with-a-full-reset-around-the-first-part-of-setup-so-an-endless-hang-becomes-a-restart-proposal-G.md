---
id: TASK-3994
title: >-
  Hardware watchdog with a full reset around the first part of setup(), so an
  endless hang becomes a restart (proposal G)
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2026-12-31 07:10'
updated_date: '2026-12-31T07:11:00Z'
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

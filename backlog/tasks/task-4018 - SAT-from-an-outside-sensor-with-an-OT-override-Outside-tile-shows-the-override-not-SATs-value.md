---
id: TASK-4018
title: >-
  SAT from an outside sensor with an OT= override: Outside tile shows the
  override, not SAT's value
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-31 22:38'
updated_date: '2026-12-31T22:38:00Z'
labels:
  - webui
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-webui (via Claude-docs, 2026-12-31 22:37): when SAT controls from an outside sensor and an OT= override (MsgID 27) is active, the Outside tile shows the override instead of the value SAT uses (v2.js:3908, 4064). Small web task, milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With SAT regulating from an outside sensor and an active OT= override, the Outside tile shows what SAT uses or clearly labels the override; a test is red on the old v2.js.
<!-- AC:END -->

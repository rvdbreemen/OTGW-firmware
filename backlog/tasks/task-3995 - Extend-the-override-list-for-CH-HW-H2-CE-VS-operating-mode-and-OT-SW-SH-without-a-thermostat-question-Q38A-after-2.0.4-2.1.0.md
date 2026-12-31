---
id: TASK-3995
title: >-
  Extend the override list for CH=/HW=/H2=/CE=/VS=/operating mode and
  OT=/SW=/SH= without a thermostat question (Q38=A, after 2.0.4; 2.1.0)
status: To Do
assignee: []
created_date: '2026-12-31 07:15'
labels:
  - firmware
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Robert's Q38=A (2026-12-31, via OMP-Coordinator): extend the override list (and its handling in firmware + REST) for CH=, HW=, H2=, CE=, VS= and the operating mode, and for OT=/SW=/SH= that no thermostat asked for. After 2.0.4. Owner later: Claude-dev. Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Override list includes CH=/HW=/H2=/CE=/VS=/operating mode and OT=/SW=/SH= without a thermostat question.
- [ ] #2 REST /api/v2/otgw/overrides and the OT log agree (one function decides).
<!-- AC:END -->

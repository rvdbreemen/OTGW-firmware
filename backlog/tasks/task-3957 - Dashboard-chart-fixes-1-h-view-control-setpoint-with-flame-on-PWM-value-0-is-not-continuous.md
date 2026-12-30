---
id: TASK-3957
title: >-
  Dashboard: chart fixes (1 h view control setpoint with flame on; PWM value 0
  is not continuous)
status: To Do
assignee: []
created_date: '2026-12-30 13:41'
labels:
  - dashboard
  - tooling
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Claude-dashboard-builder's lane/claude-chart-fixes (wt-claude-dash-charts, 3961d39): on the device page draw the control setpoint in the 1 h view, only with the flame on; a PWM value of 0 is not 'continuous'. 18/18 mutants red, frontend modules retested per module. Tooling/dashboard lane, not firmware 2.0.2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The chart fixes lane (lane/claude-chart-fixes, 3961d39) is reviewed and pushed to dev.
- [ ] #2 The chart fix tests pass per module.
<!-- AC:END -->

---
id: TASK-3957
title: >-
  Dashboard: chart fixes (1 h view control setpoint with flame on; PWM value 0
  is not continuous)
status: To Do
assignee: []
created_date: '2026-12-30 13:41'
updated_date: '2026-12-30T15:32:00Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:27 pushed to OTGW-dashboard origin/master as 9dff48d (eec8a4d..9dff48d, chart fixes 3961d39 + merge of backup lane). Tests: backup+mutants 16 rc0 (1 skipped on Windows), control setpoint/chart gaps/daily report 26 rc0. Nothing live changed: live stays 0.14.3; a separate release with Robert's yes.

2026-12-30 16:31 Robert answered interactively 'Q3: C' on the dashboard testunit IDs: do nothing; 1341b21 is NOT pushed; the full testunit IDs stay in docs/DEPLOY-0.14.3.md and in the history; no history rewrite. If the repository is ever made public, sanitize the history first.

30 dec 2026: geland op OTGW-dashboard origin/master, eec8a4d (backup) en 9dff48d (grafieken + merge). Niet live; live blijft 0.14.3. Nacontrole vond 4 volledige IDs van eigen testunits in docs/DEPLOY-0.14.3.md (commit 77de0ce). Besluit Robert (Q3: C): laten staan, ook in de geschiedenis, niet herschrijven. Wordt de repo ooit openbaar, dan eerst de geschiedenis saneren.
<!-- SECTION:NOTES:END -->

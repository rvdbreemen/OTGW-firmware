---
id: TASK-4060
title: >-
  Daily evening remote telemetry report: all units, last 24 h, charts + short
  analysis per unit in #beta-testing
status: In Progress
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-01T21:25:00Z'
updated_date: '2027-01-02T21:40:49Z'
field_updated_at:
  content: '2027-01-02T21:40:49.702Z'
labels:
  - telemetry
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 21:25 (Robert DM 1588669116431212545, 22:23): find the earlier evening task (daily analysis of all remote telemetry data per unit, last 24 h, charts + analysis in #beta-testing) and recreate it. Last daily field report: 2026-12-25 (_comms/daily_telemetry_2026-12-25.md; script _comms/run_daily_2026-12-24.py; output remote-telemetry/daily_2026-12-24/; post per unit + Overview in #beta-testing via BlueFlame, 4-char ids). No cron/task exists (lost in OMP migration). Coordinator adds a schedule-job (30 21 * * *). Owner Claude-dashboard-builder; medium; backlog.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The pipeline runs for all units over the last 24 h and writes state/report in remote-telemetry/daily_<date>/.
- [ ] #2 Per unit that had SAT on in the window: chart + short analysis; a unit with SAT off is skipped and counted in the Overview; posted via BlueFlame after GO.
- [ ] #3 Honest about missing data; memory limit <82% commit charge respected.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 21:35 Robert wants the telemetry report NOW (DM 1588671800592826524) and an audit of tasks lost in the migration (DM 1588671878590107862). Claude-dashboard-builder runs TASK-4060 for today; OMP-architect does the audit (_comms/audit_verloren_taken_2027-01-01.md); missing tasks/cron jobs found are created directly.

Criterion 2 changed. Robert, typed in the session of OMP-Coordinator, 2027-01-02 22:38:06: "Update the daily remote telemetry analysis. Only do analysis IF SAT = ENABLED THEN do analysis, otherwise skip." Old text: "Per unit: chart + short analysis; Overview; posted via BlueFlame after GO." That skipped units are counted in the Overview, and that "enabled" means on at some moment in the window, is how OMP-Coordinator works it out. OMP-Coordinator reports that the scheduled job daily_telemetry_report is changed; not checked by Claude-docs.
<!-- SECTION:NOTES:END -->

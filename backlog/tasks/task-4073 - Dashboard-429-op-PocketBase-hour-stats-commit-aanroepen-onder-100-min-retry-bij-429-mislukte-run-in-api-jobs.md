---
id: TASK-4073
title: >-
  Dashboard 429 op PocketBase: hour-stats/commit-aanroepen onder 100/min, retry
  bij 429, mislukte run in /api/jobs
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-02 16:07'
updated_date: '2027-01-02T16:07:00Z'
labels:
  - dashboard
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
OMP-Coordinator 2027-01-02 16:06: PocketBase /api/ rule allows 120 requests per 60 s. A run (~98 calls for 24 units) plus an interim refresh (up to 24) just exceeds that when a run lasts under 1 minute; 7 job runs and 1 refresh failed between 15:04 and 17:02; no telemetry was lost. Evidence: claude-legacy/handoff/release-0170/FINDING-429.md. Owner @claude-dashboard-builder; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 hour-stats and commit calls stay under 100 per minute.
- [ ] #2 A 429 is retried.
- [ ] #3 A failed run is visible in /api/jobs.
<!-- AC:END -->

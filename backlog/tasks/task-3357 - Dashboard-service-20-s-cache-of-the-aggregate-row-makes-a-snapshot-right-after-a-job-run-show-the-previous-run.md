---
id: TASK-3357
title: >-
  Dashboard service: 20 s cache of the aggregate row makes a snapshot right
  after a job run show the previous run
status: To Do
assignee: []
created_date: '2026-12-10T06:35:48Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1262000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Review finding of the 0.9.0 plan: Service.aggregate_row caches the aggregate for 20 s (service.py), so a check right after a job run can read the old run. The plan works around it (snap.py prints overview_is_from_last_job, wait 30 s). Follow-up: drop the cache when a job run finishes, or expose the cache age in /api/overview, so no operator has to know the 20 s.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A check right after a job run reads that run: red test first (cache not dropped)
- [ ] #2 Or: cache age visible in the API and documented
<!-- AC:END -->

---
id: TASK-4073
title: >-
  Backend dashboard: job runs stay under the request limit of PocketBase, and a
  failed run is always shown
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-02 16:07'
updated_date: '2027-01-02T18:32:00Z'
labels:
  - dashboard
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on live 0.17.0 on 2 January 2027: 7 job runs and 1 hot pass failed between 15:04 and 17:02 local with '429 Too Many Requests'. The calls hour-stats and commit share one PocketBase limit of 120 requests per 60 s. A run of under a minute with 24 units plus the hot pass goes just over it. /api/jobs does not show these runs, because the line of the failed run is refused too. Dashboard code only; the limit in PocketBase stays. Evidence: claude-legacy/handoff/release-0170/FINDING-429.md. Owner @claude-dashboard-builder; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 hour-stats and commit calls of the dashboard together stay under 100 in any 60 s (test red on the old code).
- [ ] #2 a call refused with 429 is tried again after a wait, and the run succeeds (test red on the old code).
- [ ] #3 a failed run is always in /api/jobs, also when its own line was refused at first (test red on the old code).
- [ ] #4 measured on the NAS after the rollout: 24 h without a job run that failed on 429, counted in the container log.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 19:26 Robert DM 1588986768068448538: dashboard rollout can be done now; no 24-hour measurement has to be waited for (entry 752).

2027-01-02 19:26: Robert gave the explicit order to roll the dashboard out now (DM 1588986768068448538; entry 752). Builder runs 0.18.0 on the NAS; master pushed to 6ee5ea3.
<!-- SECTION:NOTES:END -->

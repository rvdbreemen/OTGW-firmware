---
id: TASK-3974
title: >-
  Backfill registration dates for all pre-2.0.2 registrations: registration date
  from existing record, deletion date 2027-02-01
status: To Do
assignee: []
created_date: '2026-12-30 16:29'
updated_date: '2026-12-30T16:29:00Z'
labels:
  - tooling
  - registration
milestone: m-4
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
One-time backfill related to TASK-3963 (Robert 2026-12-30 16:29): for every pre-2.0.2 registration record without dates, fill the registration date (the existing record created/first-seen date; if absent the best fitting existing date) and the deletion date = 2027-02-01. Run once the fields exist; Remote Telemetry stays outside. Owner Claude-dashboard-builder.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every pre-2.0.2 registration record without dates has a registration date (existing created/first-seen, else the best fitting existing date) and deletion date 2027-02-01; Remote Telemetry rows are untouched.
- [ ] #2 The backfill is an idempotent one-time script with a test and a count report; runs with coordinator/Robert check on counts.
<!-- AC:END -->

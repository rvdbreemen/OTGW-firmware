---
id: TASK-3974
title: >-
  Backfill registration dates for all pre-2.0.2 registrations: registration date
  from existing record, deletion date 2027-02-01
status: To Do
assignee: []
created_date: '2026-12-30 16:29'
updated_date: '2026-12-30T18:43:00Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:31 (ADR-437): the firmware version in the record decides the date, not the missing dates alone: pre-2.0.2 (betas included) -> registration date = existing created/first-seen (or backend now), deletion date 2027-02-01; 2.0.2 and later -> registration date = now, deletion date = now + 24 months. Test both cases, plus a 2.0.1 row sent after the release.

2026-12-30 17:23 Q6 = A: ADR-437 56c2dbb88 Accepted with links in ADR-401 and ADR-431; old pre-2.0.2 rows are replaced on a clean re-registration; the yes on the counts at fill-in is also the yes for automatic deletion on 2 February 2027 without a copy.

2026-12-30 18:43 Robert Q10=A/Q11=A (DM 1587903615111008337): migration + daily cleanup + dashboard release after green; Remote Telemetry stays outside.
<!-- SECTION:NOTES:END -->

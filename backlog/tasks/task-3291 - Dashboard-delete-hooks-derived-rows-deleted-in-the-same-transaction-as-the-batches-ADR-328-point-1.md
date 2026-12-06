---
id: TASK-3291
title: >-
  Dashboard delete hooks: derived rows deleted in the same transaction as the
  batches (ADR-328 point 1)
status: To Do
assignee: []
created_date: '2026-12-06T18:42:00Z'
labels:
  - remote-telemetry
  - privacy
  - dashboard
milestone: 2.0.0
dependencies: []
ordinal: 1266000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-328 (Proposed) point 1. delete-day (otgw_dash_routes.pb.js:60-76) and delete-all (:78-90) in the OTGW-dashboard repository delete only from batches inside the hook transaction; the derived rows (dash_hot, dash_series, dash_decode_cache, dash_unit_stats; dash_aggregates emptied) go through the dashboard service in a separate call. Move them into the hook transaction. Implementation waits for Robert's acceptance of ADR-328.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After delete-day, no dash_hot, dash_series or dash_decode_cache row of that telemetry ID in the range remains; after delete-all, no derived row of that ID remains (route test)
- [ ] #2 An error injected after the batch delete rolls back batches and derived rows together; a mutant that deletes derived rows outside the transaction fails the test
- [ ] #3 Deployed to the collection point with a pb_data copy that is deleted within 7 days (ADR-328 point 2)
<!-- AC:END -->

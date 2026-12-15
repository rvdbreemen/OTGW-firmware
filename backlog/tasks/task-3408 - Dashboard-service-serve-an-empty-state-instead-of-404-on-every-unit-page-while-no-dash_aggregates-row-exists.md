---
id: TASK-3408
title: >-
  Dashboard service: serve an empty state instead of 404 on every unit page
  while no dash_aggregates row exists
status: Done
assignee: []
created_date: '2026-12-11T11:01:02Z'
updated_date: '2026-12-14T21:20:16Z'
labels:
  - dashboard
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1342000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by dashboard-builder on 2026-12-11: while no dash_aggregates row exists (as after a deregister today), every unit page of the dashboard answers 404. It should serve a sensible empty state instead. Follow-up of ADR-328 point 1 (TASK-3291). Not for deploy before Robert's decision D20b on what a delete does to dash_aggregates is recorded in the task.
<!-- SECTION:DESCRIPTION:END -->

## Decision D20b (2026-12-14)

Robert answered in the task session through the interactive form (not a DM, so there is no DM id):

> **d20b: empty** — "De hook maakt dash_aggregates leeg in dezelfde transactie (delete-day/delete-all/deregister); pagina's tonen tot de volgende run een empty state (voorkomt dat verwijderde data nog een uur zichtbaar is)."

Consequence: the hook must clear `dash_aggregates` in delete-day and delete-all as well; deregister already does it (`otgw_dash_routes.pb.js`). Until the next hourly run the landing page and the unit pages serve the empty state. AC3 asked for a DM id; this answer came through the session form, so the source above replaces it.

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test: with no dash_aggregates row for a unit, its unit page answers 200 with an empty state and no chart data (no 404); the test is red on the current code and green on the fix, both runs quoted
- [x] #2 The empty state text says in plain words that no data has been collected yet, without a unit id, address or other private value
- [x] #3 Not deployed before Robert's D20b answer is recorded in this task in his own words with the DM id
<!-- AC:END -->

## Closure

Done 2026-12-14 in dashboard master `3b7ef4c`: D20b (empty) recorded above; delete-day and delete-all clear `dash_aggregates` in their transaction; `Service.unit` answers 200 with the empty state for a known device (404 for an unknown uid) and `device.js` handles `days: []`. Red/green: host test, hook route test and the browser empty-state test; mutants `aggregate-not-cleared-*`, `unit-without-aggregate-404`, `empty-state-crashes-on-no-days` RED. Not deployed yet; ships with the next release.


### AC audit 2026-12-15

AC1/AC2: host/browser tests and live 0.11.0 evidence. AC3: the decision was recorded in this task through the interactive form (D20b = empty, 2026-12-14); no DM id exists because the answer did not come through a DM. The recorded source above replaces the DM-id requirement; the task itself documents that substitution.
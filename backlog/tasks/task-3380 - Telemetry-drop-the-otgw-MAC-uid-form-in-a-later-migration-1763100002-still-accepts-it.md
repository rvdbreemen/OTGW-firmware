---
id: TASK-3380
title: >-
  Telemetry: drop the otgw-<MAC> uid form in a later migration (1763100002 still
  accepts it)
status: To Do
assignee: []
created_date: '2026-12-10T19:45:29Z'
labels:
  - remote-telemetry
milestone: 2.1.0
dependencies: []
ordinal: 1315000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3010 (moved to In Review by the 2026-12-10 backlog audit). The telemetry ID replaced the otgw-<MAC> identity, but migration 1763100002 still accepts the old uid form. Drop it in a later migration once no unit sends it, so the MAC-derived form cannot reach the server any more.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A later migration removes acceptance of the otgw-<MAC> uid form; a test or the migration run shows that the old form is rejected and the telemetry ID form still works
- [ ] #2 Before the migration it is checked that no active unit still sends the old form (counts from the server, no personal data)
<!-- AC:END -->

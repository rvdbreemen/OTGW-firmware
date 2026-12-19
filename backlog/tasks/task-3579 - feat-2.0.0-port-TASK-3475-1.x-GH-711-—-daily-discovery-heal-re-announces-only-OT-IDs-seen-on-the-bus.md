---
id: TASK-3579
title: >-
  feat-2.0.0: port TASK-3475 (1.x, GH #711) — daily discovery heal re-announces
  only OT IDs seen on the bus
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T09:17:00Z'
updated_date: '2026-12-19T09:19:42Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1472000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GH #711 applies to dev: the ADR-170 daily heal in OTGW-firmware.ino calls markAllMQTTConfigPending(), which marks every table row and so re-creates retained configs for IDs never seen on the bus (undoes JIT, ADR-100). Port markSeenMQTTConfigPending() with otIdCarriedValueOnBus() over the persisted boiler/thermostat bitmaps. Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The daily heal marks only real OT IDs that carried a value on this bus (plus the non-OT IDs and climate/number), manual republish paths unchanged.
- [ ] #2 Host test compiles the real marking code: fails on origin/dev, passes on the fix.
- [ ] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

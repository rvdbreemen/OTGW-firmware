---
id: TASK-3579
title: >-
  feat-2.0.0: port TASK-3475 (1.x, GH #711) — daily discovery heal re-announces
  only OT IDs seen on the bus
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-19T09:17:00Z'
updated_date: '2026-12-19T14:04:12Z'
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
- [x] #1 The daily heal marks only real OT IDs that carried a value on this bus (plus the non-OT IDs and climate/number), manual republish paths unchanged.
- [x] #2 Host test compiles the real marking code: fails on origin/dev, passes on the fix.
- [ ] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red/green 2026-12-19 15:00, WSL python3, single file, temp worktree detached at the fix commit; red = src/OTGW-firmware restored from the parent commit (git checkout <fix>^ -- src/OTGW-firmware) with the fix commit's own tests; green = src restored from the fix commit. 8cf4b3470 tests/test_discovery_daily_heal_seen.py (heal skips IDs never on the bus; explicit republish marks all rows): red Ran 2 FAILED (failures=1); green Ran 2 OK. Bench AC3 open. Code landed on origin/dev, only the bench AC waits: the field proves it (In Review per Robert rule 17 Dec 08:45).
<!-- SECTION:NOTES:END -->

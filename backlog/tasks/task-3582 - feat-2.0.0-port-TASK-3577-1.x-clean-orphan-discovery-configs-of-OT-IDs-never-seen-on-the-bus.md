---
id: TASK-3582
title: >-
  feat-2.0.0: port TASK-3577 (1.x): clean orphan discovery configs of OT IDs
  never seen on the bus
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T09:17:09Z'
updated_date: '2026-12-19T19:47:52Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1475000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Applies to dev: the daily heal (until the #711 port) and older builds left retained configs for unseen IDs. Port the drip-paced cleanup (auto once after boot when the bus map is loaded, marker file, POST /api/v2/discovery/cleanup, cleanup object in GET /api/v2/discovery) reusing the dev per-ID clear pattern of TASK-648/TASK-1201. Depends on the #711 port. Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Unseen real OT IDs get zero-byte retained configs, one ID per drip tick, never IDs that carried a value; runs once automatically and on demand.
- [x] #2 Host test of the candidate selection and engine; OpenAPI and docs/api updated.
- [ ] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Port of 1.x TASK-3577. Engine in MQTTstuff.ino (isOrphanCleanupCandidate, startOrphanDiscoveryCleanup, checkOrphanCleanupAutoStart, orphanCleanupStep): one OT ID per drip tick after the pending scan, marker /disc-cleanup.done, auto start at 3600 s uptime when a v3 bus map was loaded else 86400 s, manual POST /api/v2/discovery/cleanup (202/405/409/503), GET /api/v2/discovery carries a cleanup object. Reuses clearTopologyDiscoveryForOTId (TASK-648) with a new ok out-parameter so a failed publish retries the same ID. The daily heal, the verify accessor and the duplicate walk now call markSeenMQTTConfigPending so they do not undo the cleanup.

Evidence 2026-12-19: tests/test_orphan_discovery_cleanup.py 9 tests OK on the fix (real engine code cut from MQTTstuff.ino, compiled with MSVC); on the old dev source it fails (engine cut raises, wiring checks fail). build.bat --firmware green: esp32-combo 2.0.0-beta.672+c3814fb, flash 2316883 of 2424832 bytes (95.5 percent), log build/logs/latest.log. evaluate --quick: 107 passed, 0 failed. Related tests: test_ot_thermo_file_v3 needed the new static in its prelude and is green (5 OK). Four host tests fail on this laptop and fail identically on a clean HEAD worktree (MSVC has no strlcpy; a missing stub): test_ha_force_update, test_rbp_flags_republish, test_pic_settings_cycle_drip. Not verified: the topics being emptied on a real broker (clearTopologyDiscoveryForOTId is stubbed in the host test), the auto start timing on a unit, and the REST routes on a device. AC1 and AC3 wait for the bench-tester.
<!-- SECTION:NOTES:END -->

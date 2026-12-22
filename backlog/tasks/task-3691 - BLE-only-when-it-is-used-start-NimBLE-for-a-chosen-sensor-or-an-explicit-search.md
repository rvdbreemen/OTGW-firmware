---
id: TASK-3691
title: >-
  BLE only when it is used: start NimBLE for a chosen sensor or an explicit
  search
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T02:09:49Z'
labels:
  - firmware
  - heap
  - ble
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3677000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
BLE scanning is on by default on boards with PSRAM and costs about 46 kB of internal heap (bench A/B on beta.453, field on/off of one unit on beta.580; not yet measured on 706). In the 16-17 December telemetry snapshots 6 of 12 units run BLE and none of the 6 has a chosen sensor. Changing the default alone does nothing on existing installs, because SATbleenable=true is stored there. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit." Conflicts with ADR-257 (Must Not: change BLE behaviour or defaults on boards with PSRAM): needs an amending ADR accepted by Robert before push.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 NimBLE starts only when SATbleenable is true and the board has PSRAM and one of these holds: a pinned sensor MAC, a BLE MAC on an area, a roster sensor the user gave a name or key, or a search the user started. Host test on the real source, red on the old code
- [ ] #2 A unit with a pinned sensor behaves as before after the update, without a user action
- [ ] #3 The user starts a search with the existing Rescan action; the memory comes back after a restart, and this is documented
- [ ] #4 A failed NimBLE start is logged, not marked as started and not tried again before a restart, because NimBLE leaves the controller half started; a start refused for lack of heap is tried again every 60 s
- [ ] #5 The amending ADR is accepted by Robert before the push
- [ ] #6 Bench Classic S3 with PSRAM without a chosen sensor, 3 boots per arm: free internal heap at least 40000 B higher, and a largest block of at least 20480 B on every boot
<!-- AC:END -->

---
id: TASK-3692
title: >-
  Experiment: lower the malloc-to-PSRAM threshold on boards with PSRAM, measured
  at run time
status: To Do
assignee: []
created_date: '2026-12-22T02:11:41Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3678000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
malloc requests of 4096 B and less come from internal RAM first. A lower limit (heap_caps_malloc_extmem_enable) moves the web send buffers and REST snapshots to PSRAM. Expected: lower peaks per REST request; no idle gain is proven and it does not explain the 7668 B state. Prerelease only: a debug route sets the limit at run time, default 4096, so nothing changes for users. Side effect: the 4096 B OTA buffer moves as well, so an update always runs at 4096. TASK-988 asked the same question and was closed without a measurement. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The route exists only in prerelease builds, refuses a board without PSRAM and values outside its range, and the default stays 4096 (host test)
- [ ] #2 An OTA update always runs with the limit at 4096
- [ ] #3 Bench Classic S3, one boot, alternating arms, at least 30 samples per arm: result written down against the go line fixed before the run
- [ ] #4 Decision to Robert: ship through an ADR that amends ADR-053 and ADR-263, or remove the route
<!-- AC:END -->

---
id: TASK-3693
title: >-
  Heap diagnostics: report free internal memory without RTC RAM next to the
  present value
status: To Do
assignee: []
created_date: '2026-12-22T02:14:16Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3679000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
getFreeHeap() and getMaxAllocHeap() count MALLOC_CAP_INTERNAL, which includes about 7.7 kB of RTC FAST RAM. A largest block of 7668 B is that RTC region, so the real DRAM block is smaller and unseen. Add the DMA-capable figure as a diagnostic only. It must never feed a gate: plain malloc can use RTC RAM, and gating on the smaller figure would bring back the device/info 503 fixed in TASK-3652. The block map itself is TASK-3329, the MQTT gates are TASK-3103. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The new figure is in the diagnostics output and the present fields keep their name and meaning
- [ ] #2 No admission or pacing gate reads the new figure (source test)
- [ ] #3 The field is documented in the API docs with what it counts
- [ ] #4 Bench: on both board classes the difference with the present figure is the free RTC region (about 7.7 kB)
<!-- AC:END -->

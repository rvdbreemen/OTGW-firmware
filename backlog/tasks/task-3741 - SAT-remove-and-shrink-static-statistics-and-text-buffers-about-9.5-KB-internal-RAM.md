---
id: TASK-3741
title: >-
  SAT: remove and shrink static statistics and text buffers, about 9.5 KB
  internal RAM
status: To Do
assignee: []
created_date: '2026-12-23T12:51:30Z'
labels:
  - heap
  - sat
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3700000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 1. All boards. (a) _win4h: 360 to 240 slots and 24 to 16 bytes per record, 8640 to 3840 B; its only reader drops everything older than 4 h (SATcycles.ino:484). (b) satGetWindow4hStats deltas[360], 1440 B: find p50 and p90 by counting ranks. (c) One text buffer for satTuneSaveWindow, satTuneRestoreWindow and satHCRLoadState, 2240 B. (d) _tail_samples repeats the newest part of _flow_samples, 720 B. (e) _cycleHistory is written and never read, 320 B. Sum 9520 B. The control path does not change: (a), (b) and (e) feed telemetry only, (d) must give the same values. Each part is its own commit. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. After RC1, to be finished before RC2. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host tests compare the old and the new statistics and tail values on the same random, equal, empty and wrapped rings: identical results, except a stated rounding of the packed temperatures
- [ ] #2 The shared text buffer is used on the loop task only, and a test or guard proves it
- [ ] #3 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [ ] #4 Bench on an OTGW32: idle free internal heap before and after, same settings, 3 boots per arm
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

---
id: TASK-3687
title: >-
  SAT heating-curve median: sort the sample ring in place and remove the
  permanent 5760 B scratch array
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T01:09:20Z'
labels:
  - firmware
  - sat
  - heap
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3674000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
_hcrIntraMedian() (SATcycles.ino) keeps a static float sorted[1440] (5760 B of internal .bss, nm on the beta.706 ELF) for a median that runs once a day. Its only caller satHCRAddSample() empties the ring right after it. Sorting the ring storage in place gives the same median without the copy. No SAT behaviour change. Free heap only: it does not fix the 7668 B largest-block state (TASK-3375). Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real function text: the median equals a reference for partly filled, full and wrapped rings and duplicates, and a mutant that sorts one element too few goes red
- [ ] #2 All uses of the sample ring are listed in the notes and none reads it between the sort and the reset
- [ ] #3 Build: .dram0.bss at least 5700 B lower than the same base, no sorted symbol in nm, and scripts/static_ram_baseline.json lowered in the same change
- [ ] #4 python evaluate.py --quick shows no new FAIL and the tests that read SATcycles.ino pass
<!-- AC:END -->

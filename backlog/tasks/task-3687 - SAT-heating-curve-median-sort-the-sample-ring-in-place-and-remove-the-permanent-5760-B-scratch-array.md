---
id: TASK-3687
title: >-
  SAT heating-curve median: sort the sample ring in place and remove the
  permanent 5760 B scratch array
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T01:09:20Z'
updated_date: '2026-12-22T04:33:06Z'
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
- [x] #1 Host test on the real function text: the median equals a reference for partly filled, full and wrapped rings and duplicates, and a mutant that sorts one element too few goes red
- [x] #2 All uses of the sample ring are listed in the notes and none reads it between the sort and the reset
- [ ] #3 Build: .dram0.bss at least 5700 B lower than the same base, no sorted symbol in nm, and scripts/static_ram_baseline.json lowered in the same change
- [ ] #4 python evaluate.py --quick shows no new FAIL and the tests that read SATcycles.ino pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC2, uses of _hcr_samples, _hcr_sHead and _hcr_sCount at 26a09085a (git grep over src; all in SATcycles.ino): declaration 321-323; satCycleInit() empties head and count 399-400; _hcrIntraMedian() sorts in place 1516-1525; satHCRSaveState() reads the last 96 samples in ring order 1551-1565; satHCRLoadState() fills from slot 0 1607-1619; satHCRReset() empties 1628-1629; satHCRAddSample() adds 1642-1647, checks the count 1662, empties 1671-1672. On the loop task nothing reads the samples between the sort (1663) and the emptying.

Second reader (otgw-architect, 2026-12-22, by reading only): could not refute the change; the median stays the same, no control code reads the advice, no recorded SAT decision is touched. Known and accepted: satHCRSaveState() can run on the web server task after a filesystem upload and could then save half-sorted samples; satCycleInit() empties them after the load at boot, so no effect was found.

Test for the repair of head and count (line 1642) added after that review: the real start of satHCRAddSample() from 8 start states, and a mutant without the line. AC1 stays open until that file has run. AC3 needs a build: the 5760 B is calculated from the array size.

AC1 evidence, 2026-12-22 05:32, on the tree of 26a09085a plus the extended test: tests/test_sat_hcr_median_in_place.py, 6 tests OK in 24 s (MSVC). Rings of 0 to 2880 samples against a Python reference, the one-element-short mutant differs, and the mutant without line 1642 differs.
<!-- SECTION:NOTES:END -->

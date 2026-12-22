---
id: TASK-3687
title: >-
  SAT heating-curve median: sort the sample ring in place and remove the
  permanent 5760 B scratch array
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T01:09:20Z'
updated_date: '2026-12-22T17:06:51Z'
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
- [x] #3 Build: .dram0.bss at least 5700 B lower than the same base, no sorted symbol in nm, and scripts/static_ram_baseline.json lowered in the same change
- [x] #4 python evaluate.py --quick shows no new FAIL and the tests that read SATcycles.ino pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC2, uses of _hcr_samples, _hcr_sHead and _hcr_sCount at 26a09085a (git grep over src; all in SATcycles.ino): declaration 321-323; satCycleInit() empties head and count 399-400; _hcrIntraMedian() sorts in place 1516-1525; satHCRSaveState() reads the last 96 samples in ring order 1551-1565; satHCRLoadState() fills from slot 0 1607-1619; satHCRReset() empties 1628-1629; satHCRAddSample() adds 1642-1647, checks the count 1662, empties 1671-1672. On the loop task nothing reads the samples between the sort (1663) and the emptying.

Second reader (otgw-architect, 2026-12-22, by reading only): could not refute the change; the median stays the same, no control code reads the advice, no recorded SAT decision is touched. Known and accepted: satHCRSaveState() can run on the web server task after a filesystem upload and could then save half-sorted samples; satCycleInit() empties them after the load at boot, so no effect was found.

Test for the repair of head and count (line 1642) added after that review: the real start of satHCRAddSample() from 8 start states, and a mutant without the line. AC1 stays open until that file has run. AC3 needs a build: the 5760 B is calculated from the array size.

AC1 evidence, 2026-12-22 05:32, on the tree of 26a09085a plus the extended test: tests/test_sat_hcr_median_in_place.py, 6 tests OK in 24 s (MSVC). Rings of 0 to 2880 samples against a Python reference, the one-element-short mutant differs, and the mutant without line 1642 differs.

Landed on dev with aed94ad3e (2.0.0-beta.736), pushed 2026-12-22 16:05:21, alpha message 1584950023442010163. Build: ino.bin sha256 7bc47a827171. evaluate.py --quick on aed94ad3e: 110 passed, 0 warnings, 0 failed. Short bench check of that binary PASS on .63 (Classic S3, PSRAM) and .76 (OTGW32, no PSRAM): over the web app and filesystem, MQTT connected, page 200, no crash log, settings diff empty.

AC3 evidence: size of the two ELF files, 736 (aed94ad3e) against 732 (58058bbe6): .dram0.bss 107920 against 113680, 5760 B lower; total static internal RAM 241291 against 247035, 5744 B lower. nm shows no sorted symbol in 736. Difference with the AC text: scripts/static_ram_baseline.json is lowered in a separate commit after the build (this one, 247111 to 241291), on the coordinator's order, because the figures need a finished build.

AC4 evidence: evaluate.py --quick as above. 56 host test files on 82272efca (src, tests and scripts equal to aed94ad3e): 53 PASS by the runner, 3 judged green by hand (two skip a subtest without the AsyncTCP source, run apart: ok; one has its own result format, 0 failures). The test of this task on the old code (58058bbe6): 3 of 6 red as expected; on the new code 6 of 6 OK in 29 s.

Memory in use, one reading per build at uptime 2 min on .63: free heap 29240 B and largest block 16372 B, beta.732 had 23228 B and 8180 B. One reading each, so no proof of the exact gain in use. Not shown: that page loads or MQTT refusals improve.

Correction to the AC4 note above (otgw-dev-2, 2026-12-22 16:24): AC4 is open again. The 56 files hold 5 of the 40 test files that name SATcycles.ino; the other 35, among them the ones that compile the whole SAT control loop, were not run on this code. They run next, and AC4 is ticked only when they are green.

AC4 evidence, 2026-12-22 18:05: all 40 test files that name SATcycles.ino have now run with exit code 0 (5 on 82272efca, 35 on 5a98ffcb5; src and tests of both equal to aed94ad3e). The second run held 120 files, 1619 Python tests and 5 .mjs files, 0 failures; list and log in OTGW-field-data/_builds/artifacts-b2b/testlist-736-gap.txt and tests-5a98ffcb5/summary.log. evaluate.py --quick rc 0. Of the SATcycles.ino readers, 2 tests in test_sat_pwm_live_flow_duty_2993.py stay skipped if that file is among them: the old code of TASK-2993 no longer compiles in the present harness.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The daily heating-curve median is sorted in place, so the 5760 B static copy is gone. AC1: test_sat_hcr_median_in_place.py, 6 tests, red on 58058bbe6 (3 of 6) and green on the new code; mutants differ. AC2: uses listed in the notes, none reads between sort and reset. AC3: .dram0.bss 5760 B lower in the ELF (107920 against 113680), no sorted symbol, baseline lowered to 241291. AC4: evaluate.py --quick rc 0 and all 40 test files that name SATcycles.ino pass. Released in 2.0.0-beta.736 (aed94ad3e), short bench check PASS on both bench units. Not shown: fewer slow pages or refused MQTT messages.
<!-- SECTION:FINAL_SUMMARY:END -->

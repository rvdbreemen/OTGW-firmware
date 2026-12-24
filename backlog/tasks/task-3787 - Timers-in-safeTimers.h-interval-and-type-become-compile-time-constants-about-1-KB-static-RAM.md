---
id: TASK-3787
title: >-
  Timers in safeTimers.h: interval and type become compile-time constants, about
  1 KB static RAM
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T23:28:05Z'
updated_date: '2026-12-24T08:39:29Z'
field_updated_at:
  status: '2026-12-23T23:50:33.456Z'
  assignee: '2026-12-23T23:50:33.456Z'
  content: '2026-12-24T08:39:29.062Z'
labels:
  - heap
  - timers
milestone: 2.0.0
dependencies: []
priority: high
type: enhancement
ordinal: 3743000
workflow_history:
  - at: '2026-12-23T23:29:52Z'
    status: To Do
  - at: '2026-12-23T23:50:33Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T08:22:27Z'
    checked: {ac: [1, 3]}
  - at: '2026-12-24T08:39:29Z'
    checked: {ac: [4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
getParam() is a C function with variable arguments, so the compiler sets the interval and the type of every timer at run time and protects each with an 8 B guard. In the beta.783 image (43f9f584f) the 31 timers inside functions take 1458 B: 93 guards of 8 B, 93 variables and alignment. A constexpr template with the same name and arguments lets the compiler fill them in; no DECLARE_TIMER line changes. Expected saving 1.0 to 1.1 KB (calculated). The guard of the due time stays. Analysis: OTGW-field-data/_comms/timers-static-ram-20261224/judgement.md. Robert, interactive in the otgw-heap session, read back 2026-12-24 00:13: chose "Taak, in RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The image has no guard variable for the interval or the type of any timer (symbol table before and after)
- [ ] #2 scripts/check_static_ram.py on the build shows the measured saving, and the baseline is lowered to it
- [x] #3 A host test shows the same start values and the same DUE() times on the old and the new macro, including the timers that change their interval and the start offset of the 5 minute timer
- [x] #4 python evaluate.py --quick shows no new FAIL and the host tests that read safeTimers.h pass
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Host test on every DECLARE_TIMER line of the firmware: old and new getParam() give the same interval, due time and type, and the new one works in a static_assert (test_timer_macros_compile_time.py). 2. getParam() becomes a constexpr template with the same name and arguments. 3. Own commit after TASK-3786. 4. Build: symbol table before and after, scripts/check_static_ram.py, baseline lowered to the measured value. 5. One bench run together with TASK-3786.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24, otgw-heap. getParam() is a constexpr template with the same name and arguments. Host test test_timer_macros_compile_time.py: every DECLARE_TIMER line gives the same interval, due time and type as the old function and the new one works in a static_assert; the old header does not pass it. One test file with all 43 timer lines, ESP32-S3 compiler: guard variables 99 to 33 (the guard of the due time stays), .bss 1700 to 588 B, so 1112 B less in that file. The saving in the image and the new baseline follow from the build.

2026-12-24, on beta.807 (914e28fa8), which stands at the static RAM limit. Counted in its ELF: the 31 timers inside functions take 1470 B with alignment gaps, 62 of the 93 guards belong to an interval or a type. Expected saving about 950 B, at least 496 B (62 guards of 8 B); calculated, the build measures it. This commit goes before TASK-3786 for that reason. AC1, AC2 and the bench are open until the build.

2026-12-24, host tests on 914e28fa8 with only this change, all green: the timer macro test and 16 files that read safeTimers.h or run the SAT loop, network and settings code on it (17 of 17). evaluate.py --quick: 0 failed. Not run on this commit: test_sat_lowload_contract.py (30 minutes).

2026-12-24: the code is on dev since 08:41 (9366793ea, code of beta.813).

AC1: 62 guard variables of an interval or a type in the ELF of beta.807, 0 in the ELF of beta.813 (OTGW-field-data/_comms/timers-static-ram-20261224/elf_807_813.md). AC2 stays open: static RAM 241843 B to 240835 B, 1008 B less; the baseline is lowered after TASK-3741 and TASK-3742 have landed.

AC4 stays open: test_sat_lowload_contract.py reads safeTimers.h and has not run on this change.

AC4 (2026-12-24), replaces the earlier note that AC4 stays open: the 14 other test files that name safeTimers.h were green on this change (result file of otgw-heap, 17 lines, all rc=0, last written 06:18:41, names compared by otgw-heap). test_sat_lowload_contract.py ran green in a run of the coordinator on 9366793ea, which holds this change: rc=0, 407 s, 09:07:40 (rc1_test.log). evaluate.py --quick: 0 failed. The three tests of TASK-3786 also name the file; their result is in that task.
<!-- SECTION:NOTES:END -->

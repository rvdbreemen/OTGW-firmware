---
id: TASK-3741
title: >-
  SAT: remove and shrink static statistics and text buffers, about 9.5 KB
  internal RAM
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T12:51:30Z'
updated_date: '2026-12-24T18:36:54Z'
field_updated_at:
  status: '2026-12-24T14:38:17.361Z'
  content: '2026-12-24T18:36:54.977Z'
labels:
  - heap
  - sat
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3700000
workflow_history:
  - at: '2026-12-24T10:06:07Z'
    checked: {ac: [2]}
  - at: '2026-12-24T12:43:09Z'
    checked: {ac: [3]}
  - at: '2026-12-24T12:56:53Z'
    checked: {ac: [5]}
  - at: '2026-12-24T13:18:59Z'
    checked: {ac: [1]}
  - at: '2026-12-24T14:38:14Z'
    checked: {ac: [4]}
  - at: '2026-12-24T14:38:17Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 1. All boards. (a) _win4h: 360 to 240 slots and 24 to 16 bytes per record, 8640 to 3840 B; its only reader drops everything older than 4 h (SATcycles.ino:484). (b) satGetWindow4hStats deltas[360], 1440 B: find p50 and p90 by counting ranks. (c) One text buffer for satTuneSaveWindow, satTuneRestoreWindow and satHCRLoadState, 2240 B. (d) _tail_samples repeats the newest part of _flow_samples, 720 B. (e) _cycleHistory is written and never read, 320 B. Sum 9520 B. The control path does not change: (a), (b) and (e) feed telemetry only, (d) must give the same values. Each part is its own commit. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. After RC1, to be finished before RC2. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host tests compare the old and the new statistics and tail values on the same random, equal, empty and wrapped rings: identical results, except two stated differences: the rounding of the packed temperatures, and a pause of more than about 6 days between two cycles, which is stored as the largest value
- [x] #2 The shared text buffer is used on the loop task only, and a test or guard proves it
- [x] #3 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [x] #4 Bench on an OTGW32: idle free internal heap before and after, same settings, 3 boots per arm
- [x] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Red test tests/test_sat_static_buffers_3741.py on the current code. 2. One commit (beta.773) for (a) window ring 240 x 16 B, (b) percentiles without a copy, (d) tail read from the flow ring, (e) unread cycle history removed. Callers by graph.py: satControlLoopRun() calls satGetWindow4hStats(); satCycleOnFlameChange() and satCycleSample(), called from satControlLoopRun() and satUpdateSimulation(), reach the rest; satCycleInit() from initSAT(). 3. All tests that use SATcycles.ino, then the build in a slot, the static RAM figures and the bench. 4. (c) after TASK-3730 and TASK-3694.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Correction (2026-12-23): 240 slots are enough for 4 hours of 1 minute cycles, but a cycle counts from three 1 Hz samples (SATcycles.ino:30), so more than 240 cycles in 4 hours is possible under extreme short cycling. The statistics then cover the newest 240 cycles instead of the newest 360. The control does not change. Robert, typed 2026-12-23 14:09: "Ik wil niet dat je voor geheugen verbeteringen SergeantD gaat vragen, dat moet gewoon door."

Bug found with it: i4hCycles is a uint8_t (SATtypes.h:215, assigned at SATcycles.ino:498), so more than 255 cycles in 4 hours wraps in sat/4h_cycles. With at most 240 slots the wrap cannot happen any more.

Part (c) is wider than described: one text buffer replaces five, among them climAttrBuf (SATcontrol.ino:6281) and _sat_tuneHistBuf (:6011), about 1280 B shared. Order agreed with the SAT session: (c) lands after TASK-3730 and TASK-3694, in a later build when those are late. The task stays open until (c) is in and must be complete before RC2.

Parts (a), (b), (d), (e), 2026-12-23. Open source search: not needed, this only shrinks our own arrays. The record is 16 bytes: temperatures in 1/256 degree (the step of OpenTherm f8.8, so p90 of a boiler value stays exact), the off gap in 29 bits (capped at 6.2 days, never read as unknown), the class in 3 bits. p50 and p90 are found with 15 counting passes over the ring.

Red and green, rc1_test: test_sat_static_buffers_3741.py on the code of 30e74b290: Ran 10, 5 failures (record 24 B x 360 slots, the deltas copy, _tail_samples, _cycleHistory, and 300 cycles published as 44) with the 5 figure tests green; on the change: Ran 10, OK. test_sat_tail_percentile.py: Ran 9, OK, 1 skipped (AddressSanitizer). The other tests that use SATcycles.ino run after this commit; nothing is built yet, so the saving is calculated.

2026-12-23, red/green on e8dce0cd4 (host, MSVC, batch log heap-druk-files/first.jsonl): tests/test_sat_static_buffers_3741.py Ran 15, OK. The same file on the code of c11bbb8e8 (before the review fixes F1 and F2): 3 failures (delta 127.996 after a flush; duty 0.1667 instead of 0.25; duty 0.1667 instead of 0.2083 with 300 cycles). On the code before this task (6d56f3e62): 6 failures, among them 300 cycles published as 44 and 360 as 104, and a ring of 8640 B instead of 3840 B. test_sat_tail_percentile Ran 9, OK (1 skipped); test_sat_cycle_classifier Ran 49, OK.

2026-12-23: test_sat_telemetry_wire gave 2 errors on e8dce0cd4. Cause: the removed cycle history took its section heading with it, and three test files cut the source at that heading (test_sat_pwm_override, test_sat_overshoot_sustain, test_sat_mode_guards_3151). They now cut at the first heading after "EMA Fractions". The text that extract_cycles() cuts is byte for byte the same on the code of beta.772 and on this change (13298 characters), so tests that use only that cut get the same input as before.

2026-12-24, beta.814 on 55ce1c423. Review by otgw-architect: one change asked, second look GOOD. The fault: a flush over REST runs on async_tcp and set head and count of the 4 h ring to 0 while the loop task wrote a cycle; the statistics then read old records until 240 new cycles were in. Now the flush raises a flag and only the loop task empties the ring. Test test_a_flush_during_the_write_of_a_cycle_loses_no_later_cycle runs the real satFlushCycleWindow() after the n-th read of head or count: the version before the repair fails at 34 of 40 moments, the repaired version at none.

For AC 1, besides the rounding of the temperatures to 1/256 degree (at most 1/512 off, clamped at +-127): a known off gap longer than 6.2 days counts as 6.2 days in the average off time. Register entry 416 (short hot-water burns stay in the cycle list and the 4 h window) still holds for the window and for the last cycle; the removed list of 16 had no reader. Entries 266 and 268 are followed.

2026-12-24, tests on this change (on 55ce1c423, rc1_test queue): test_sat_static_buffers_3741.py Ran 17, OK; 20 files that reach SATcycles.ino green (07:37 to 07:45); evaluate.py --quick 0 failed. The other 24 files and test_sat_lowload_contract.py run on the commit itself; their result goes into the ledger of beta.814. Not verified yet: the build, the measured static RAM (AC 3), the bench (AC 4) and part (c) (AC 2).

2026-12-24: the task stays in RC2 and part (c) is with the SAT session. Robert, interactive in the coordinator session, recorded 09:34: "Erin houden (Recommended)".

2026-12-24 otgw-docs: beta.814, the first part, is on dev since 10:23 (b02d4eb15, beta.823). Static internal RAM of beta.823 is 233563 B, delta 0 against the new limit (6b5a63e6d lowers it from 241843 B; TASK-3787 is in that figure too), ledger 2.0.0-beta.823+5d0cbb4, 09:04. Bench M1 on .76 (OTGW32, no PSRAM), 10:18, 3 boots per build, same script and settings: free heap at rest 66872, 66868 and 66864 B against 59608, 59640 and 59636 B on beta.813, medians 7232 B apart, expected 7272 B. Largest block 31732 B in all six boots. One reading per build on .63 (10:01): 4964 B more free heap. AC2 to AC4 are not ticked: part (c) still changes the code and the figures.

2026-12-24, part (c), beta.833 (SAT session): one buffer of 1280 B (_sat_textBuf, SATcurveTune.h) replaces five static buffers, 4544 B together, measured per symbol in the ELF of beta.823 (5d0cbb4da). Expected 3264 B less static RAM, by calculation; the build with beta.834 has to confirm it. AC2: SatTextBufLock gives the buffer only on the loop task and to one user at a time; tests/test_sat_shared_text_buffer_3741.py proves it, with three mutants of the guard that go red.

Tests of part (c), 2026-12-24, on f703d708d or 5e07b5a9e with the change on top (the SAT sources are the same in both): new test 12 of 12 (09:57), red on beta.823 and on the first version with a message per check; test_sat_sim_end_restore.py 7 of 7; trace of 8 scenarios, 7597 commands to the boiler, identical before and after (10:00; that program has no file system); 72 files that touch the changed names and 32 that reach SATtypes.h green (10:04 to 11:05). The red proof came after the source change, on copies of the old code. otgw-architect read the source. Evidence: OTGW-field-data/_evidence/task-3741c/. Not tested: a build, the linker map, a real unit.

Part c (beta.833, commit 11bda3ef7), measured by otgw-heap in the ELF of 2.0.0-beta.835+eab8669 against beta.823: 3264 B less static RAM, equal to the calculation (4544 B gone, 1280 B new). Gone: the buffers of satTuneSaveWindow (1280 B), satTuneRestoreWindow (1280 B), satHCRLoadState (960 B), climAttrBuf (512 B) and _sat_tuneHistBuf (512 B). New: _sat_textBuf, once, 1280 B. Whole build: static internal RAM 224136 B, 9427 B less than beta.823 (parts 833 and 834 together, and smaller changes). App image 2350464 B against 2348960 B: 1504 B more for all seven betas in this build. Source: ledger 2.0.0-beta.835+eab8669, 11:32 and 11:33.

otgw-architect approved part c on 2026-12-24 (source of 11bda3ef7, ELF of 823 against 835, the red and green logs); no separate build of 833 is needed. Flash (ADR-390): part c grew the app image by about 560 B, about 430 B of code and about 130 B of new log texts; an estimate from the two ELF files, because other betas may have changed the same functions. Reason: one shared buffer needs a guard and a log line for when it is in use. A file scripts/flash_allowances/TASK-3741.json is needed only if TASK-3797 takes a baseline older than RC2.

AC2, run again on the RC2 commit (2026-12-24): tests/test_sat_shared_text_buffer_3741.py, 12 of 12 on eab86695c (_evidence/rc2-full/result.txt, 11:30).

AC3 (2026-12-24): scripts/static_ram_baseline.json went from 233563 to 224136 (commit cfccdafe9, on dev with b5e5f3d4a). There is no measurement before and after on one commit base; what exists is the figure per buffer (part c 3264 B) and beta.823 against beta.835 with other changes in between. Accepted by Robert, interactive in the coordinator session, 12:33 on 2026-12-24: "Ja, dit is genoeg (Recommended)". Remaining risk: the effect of this task alone is not measured apart from the other changes.

AC4, measured but not ticked yet (OTGW32 at rest, no page open, ledger 2.0.0-beta.835+eab8669, 12:38 and 12:42): free heap 66872, 66868 and 66864 B on beta.823 against 96976, 96976 and 96944 B on beta.835. The bench tool refused the third start of beta.835 (one part of 5 s was 1992 B lower); its value was read by hand. The gain is that of the whole build, not of this task alone.

2026-12-24 otgw-docs: AC5 is met. evaluate.py --quick on 6feaa496c, 2026-12-24 13:52: 111 passed, 0 failed, 1 warning (the SAT reference is not checked out in that tree); src, platformio.ini, build.py and evaluate.py are the same there as in eab86695c (RC2). Log: OTGW-field-data/_comms/evidence-20261224/evaluate_quick_6feaa496c.log. On eab86695c test_sat_static_buffers_3741.py 17 OK and test_sat_tail_percentile.py 9 OK.

AC1 stays open. The tests compare old and new on random, equal, empty and wrapped rings and are green, but there is a second difference that the text does not name: a gap of more than about 6 days between two cycles is stored as its largest value (test_a_gap_of_more_than_six_days_stays_a_known_gap). The text names only the rounding of the temperatures.

2026-12-24 otgw-docs: AC1 has a new text and is met. Robert, interactive in the coordinator session, 14:13: "Ja, in de tekst noemen (Recommended)". Old text: "... identical results, except a stated rounding of the packed temperatures". Both differences have their own test in tests/test_sat_static_buffers_3741.py (17 OK on eab86695c): test_temperatures_between_the_steps_are_rounded_to_a_256th and test_a_gap_of_more_than_six_days_stays_a_known_gap. AC4 stays open until the extra start is in the build ledger.

2026-12-24 otgw-docs: AC4 is met. OTGW32 without PSRAM, idle, no page open, same settings, free internal heap: beta.813 (before this task) 59608, 59640 and 59636 B; beta.823 (with the first part) 66872, 66868 and 66864 B; beta.835 (with both parts) 96976, 96976, 96948, 96932 and 96968 B, five starts that the tool accepted. The start that was read by hand (96944 B) is not counted. Ledgers 2.0.0-beta.823+5d0cbb4 (10:18) and 2.0.0-beta.835+eab8669 (12:38 and 15:23). The step from 823 to 835 holds other changes too, mainly TASK-3743.

2026-12-24, otgw-bench-tester, AC4: Free heap at rest, no page open: 96948, 96932, 96968 B on beta.835 (15:23), no start refused by the bench tool. Together with 96976 and 96976 B that is five valid starts; the start that was read by hand (96944 B) is no longer needed. Old side unchanged: 59608, 59640, 59636 B on beta.813; beta.823 in between 66872, 66868, 66864 B.
The step from 823 to 835 is that of the whole build, not of this task alone.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The static statistics and text buffers of SAT are smaller. Parts a, b, d and e are in 2.0.0-beta.814, part c in 2.0.0-beta.833 (11bda3ef7); both are public in 2.0.0-beta.835 (RC2, eab86695c).

Evidence per criterion:
- AC1: tests/test_sat_static_buffers_3741.py 17 OK and test_sat_tail_percentile.py 9 OK on eab86695c; each of the two stated differences has its own test. The text follows Robert's answer, interactive 14:13 on 2026-12-24: "Ja, in de tekst noemen (Recommended)".
- AC2: tests/test_sat_shared_text_buffer_3741.py 12 OK on eab86695c; three mutants of the guard go red.
- AC3: scripts/static_ram_baseline.json went from 241843 to 233563 B (6b5a63e6d) and to 224136 B (cfccdafe9). There is no build before and after on one commit base; Robert accepted that, interactive 12:33 on 2026-12-24: "Ja, dit is genoeg (Recommended)".
- AC4: bench on an OTGW32 at rest, free heap about 59.6 kB on beta.813, 66.9 kB on beta.823 and 97.0 kB on beta.835; three, three and five starts. Ledgers 2.0.0-beta.823+5d0cbb4 (10:18) and 2.0.0-beta.835+eab8669 (12:38 and 15:23).
- AC5: evaluate.py --quick 111 passed, 0 failed (6feaa496c, same firmware source as eab86695c).

Risk that stays: the effect of this task alone is not measured apart from the other changes. By the sizes in the ELF part c gives 3264 B. Not tested: a run with SAT that controls a real boiler. No field signal was read back. Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->

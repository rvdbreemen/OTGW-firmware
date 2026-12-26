---
id: TASK-3862
title: >-
  OT-Direct: BS= in master mode and TP= are answered as done when the queue is
  full, but are not sent
status: In Review
assignee:
  - otgw-dev
created_date: '2026-12-25T15:26:46Z'
updated_date: '2026-12-26T22:26:41Z'
field_updated_at:
  status: '2026-12-26T02:29:08.071Z'
  assignee: '2026-12-25T19:56:11.070Z'
  content: '2026-12-26T22:26:41.792Z'
labels:
  - bug
  - ot-direct
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3818000
workflow_history:
  - at: '2026-12-25T15:26:49Z'
    status: To Do
  - at: '2026-12-25T19:56:11Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T01:52:54Z'
    checked: {ac: [6]}
  - at: '2026-12-26T02:29:08Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 7, 8]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
BS= sets the room setpoint that the boiler gets (MsgID 16). In OT-Direct master mode, without a thermostat, the gateway sends that message itself. When the queue to the boiler is full, the message is dropped, but the command is still answered as done.

Robert, interactive in the coordinator session, 2026-12-25, about 16:17: "Ook vóór RC3".

Read in the code of dev, not run: the BS= branch of handleOTDirectCommand() in OTDirect.ino does not look at the result of enqueueWriteCommand() and then writes the normal answer. The function itself does return "refused" to its caller, so the answer and the result disagree. The new value is already kept as the BS= value, but it is not in the list of messages that are sent again and again, so it does not go out later by itself. The MQTT room_setpoint keeps its value only after the message fitted in the queue.

TP= (read or write a slave parameter) has the same fault: when the message does not fit in the queue, only a debug line says so and the normal answer is still written. Here the caller is not told either, because the branch does not mark the command as refused. Robert, interactive in the coordinator session, 2026-12-25, about 16:35: "Ja, in dezelfde taak".

The BS= fault is older than TASK-3860. The second reader of that change found it (OTGW-field-data/_comms/rc3-net-20261225/notes/919.txt, limit c).

Build number 920, otgw-dev, before RC3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A BS= in master mode that does not fit in the queue is reported as refused, not answered as done, and nothing is lost without a word.
- [x] #2 After a refused BS= the value that the gateway keeps agrees with what is really sent to the boiler.
- [x] #3 A host test on the real code is red on the old code and green on the fix, for criteria 1 and 2.
- [x] #4 BS= in gateway mode, BS=0, and BS= while a TT= or TC= is active behave as before.
- [x] #5 evaluate.py --quick shows no new FAIL.
- [x] #6 Bench on an OTGW32 in master mode: BS= with a full queue is reported as refused, or the notes say why this cannot be shown on a unit.
- [x] #7 A TP= that does not fit in the queue gets no normal answer and is reported as dropped. A host test on the real code is red on the old code and green on the fix.
- [x] #8 The static RAM of the image does not grow.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25: TP= added to this task, with criteria 7 and 8, on the word of Robert (about 16:35, quoted above).

2026-12-25 19:51, note of otgw-dev, entered by otgw-docs. Known effect of TASK-3774 (beta.897, not on dev yet), agreed with otgw-dev-2: with that change an OTGW32 without a thermostat sends about one message per second, and commands take turns with the schedule. ADR-378 estimates up to 24 s for twelve waiting commands, where it was about 3 s. A full queue is therefore more likely than before. Until TASK-3860 (beta.932) and TASK-3862 (beta.933) are on dev, a TT=, TC=, BS= or TP= that does not fit is still answered as done. Not measured on a unit.
New build numbers: TASK-3860 is beta.932 (was 919), TASK-3862 is beta.933 (was 920).

2026-12-25, otgw-dev, beta.933. BS= and TP= with a full queue to the boiler are refused: no answer, and the caller hears "Dropped". Before, both were answered as done and lost.

Criterion 1: in master mode the write of MsgID 16 goes into the queue first; without room nothing else happens. Criterion 2: a refused value is not kept, so a later TT=0 does not put it on the boiler, a thermostat that comes back does not get its setpoint replaced by it, and the value of before stays what the gateway keeps and sends. TP= now follows the rule that RR=, RS=, PM=, MH=, MW= and M2= have since TASK-1804, in both modes. SAT already sends TP= and MM= again when one of them is dropped; now it is told on an OTGW32 too.

Criterion 3, red on the code before it (beta.932), all by assertion, 0 errors: 5 tests in tests/test_otd_bs_full_queue_3862.py and 1 in tests/test_otd_ring_full_no_echo.py, exactly the expected set. Green on this code: test_otd_bs_full_queue_3862.py 14 green, with 9 wrong variants that are each noticed, and test_otd_ring_full_no_echo.py 3 green. Criterion 4, gateway mode, BS=0 and BS= next to a TT= or TC=: the control tests in the first file, and test_otd_pic_float.py 19 green, test_otd_tt_pic_parity.py 52 green, test_otd_bare_commands.py 5 green. SAT: test_sat_cmd_cache.py 31 green.

The way BS= was found: all callers of the function that queues a write were laid side by side; this was the only one that ignored a refusal. TP= came out of the same look at the commands that queue a frame.

Limits that stay: (a) two TP= for different parameters within the same wait still replace each other in the queue, because it keeps one frame per MsgID, and both are answered as done. (b) A command that waits as text for the loop is answered as queued; when it is refused later the caller is not told.

Size, from one measuring build of the whole row up to beta.933 on 2026-12-25 (never flashed), against beta.923+6454054: image 2365728 B against 2362960 B (+2768 B), static RAM 221788 B against 221768 B (+20 B). None of those 20 B are for this task: it adds no variable. Not done: no run on a unit (criterion 6). No tick in this note.

2026-12-26 otgw-docs, evidence opened and read. #6: bench on an OTGW32 in master mode, no boiler, no thermostat, SAT off, 2.0.0-beta.934+888ed60: with a full queue (highest 11, one of the 12 places stays free) BS=21 gets no answer and no write of room setpoint 21 reaches the line; TP=11:0=5 gets no answer either. On beta.923 the same script got "done" for both. Evidence: OTGW-field-data/_builds/2.0.0-beta.934+888ed60.md, line of 02:35, and OTGW-field-data/bench-76/2026-12-26/934/queue_full_934.log.

2026-12-26 otgw-docs, evidence opened and read. On dev in 48cd734dd. tests/test_otd_bs_full_queue_3862.py 14 green and test_otd_ring_full_no_echo.py 3 green, on the source of dev, 2026-12-26 03:19 (OTGW-field-data/_comms/rc3-net-20261225/results/on-dev-934). On the code before it 6 tests red, exactly the expected ones (OTGW-field-data/_comms/task-3862-20261225/results, old933).

#1: test_1_a_bs_that_does_not_fit_is_not_confirmed. #2: test_2_a_refused_value_does_not_reach_the_boiler_later, test_2_a_refused_value_does_not_rewrite_a_thermostat_later, test_2_the_value_of_before_a_refused_one_stays. #3: the red run above. #4: the control tests in the same file, and the five files named at criterion 8 of TASK-3860. #5: evaluate.py --quick on dev: 0 failed. #7: test_tp_that_does_not_fit_is_not_confirmed.

#8, measured by otgw-docs: the variables of the ELF files of beta.923 and beta.934 compared by name. Two are new, webRefusedMs and webRefusedSeen, both of TASK-2038. None is of this task.

Bench by otgw-bench-unit2, 2026-12-26 22:57 to 23:23, on an OTGW32 without PSRAM with RC3 (2.0.0-beta.999+e3f3b88, app sha256 4855f2996424bd0c4e3da9ab569819577101e5f3ee5cf171a91ab0450400db1c; app only, the web files were of beta.803), SAT off, no boiler, no thermostat, one run. Master mode, MI=1275, queue full: BS=20.5 and TP=13:1 are logged as dropped, get no normal answer, and no MsgID 16 or 13 goes out in 12 s. REST still answers 202 to both, because it answers before the command runs. Evidence: ledger of 2.0.0-beta.999+e3f3b88 (23:24 and 23:25), OTGW-field-data/bench-unit2/rc3. Output read by otgw-docs, no tick.
<!-- SECTION:NOTES:END -->

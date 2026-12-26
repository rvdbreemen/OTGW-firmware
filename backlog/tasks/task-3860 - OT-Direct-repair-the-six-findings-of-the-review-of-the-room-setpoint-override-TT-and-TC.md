---
id: TASK-3860
title: >-
  OT-Direct: repair the six findings of the review of the room setpoint override
  (TT= and TC=)
status: In Review
assignee: []
created_date: '2026-12-25T14:18:54Z'
updated_date: '2026-12-26T02:29:28Z'
field_updated_at:
  status: '2026-12-26T02:29:06.383Z'
  content: '2026-12-26T02:29:28.913Z'
labels:
  - bug
  - ot-direct
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3816000
workflow_history:
  - at: '2026-12-25T14:18:56Z'
    status: To Do
  - at: '2026-12-26T01:52:52Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 10]}
  - at: '2026-12-26T02:29:06Z'
    from: In Progress
    status: In Review
    checked: {ac: [2, 3, 4, 5, 6, 7, 8, 9]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-25, asked at 14:55 and answered by 15:17, exact minute not recorded: "Alles repareren", on the review of TASK-3571, before RC3.

The review was done by reading the code, nothing was run: OTGW-field-data/_comms/task-3571-20261225/review-3d29236ce.md. The numbers are those of the review. Findings 3 and 4 come from 3d29236ce (TASK-3571), the other four are older.

2. When a TC= does not fit in the queue to the boiler, the command is still answered as done, and SAT does not try again until its target changes.
3. A second TT=0 does not send the zero for MsgID 100 again. When the first one was lost, the boiler keeps the old flags.
4. GW=2 and TC=21 in one pass, with OTDenableslave off and a thermostat connected: TC= is confirmed and then cleared without a word.
5. TT=0 just before the first message of a thermostat: the waiting zero for MsgID 100 still goes out after the switch to gateway mode. ADR-376 says that it must not.
6. "Dropped" can be reported while the override is active: MsgID 16 did fit in the queue and MsgID 100 did not.
7. A new command replaces a waiting one with the same MsgID in its old place. When the queue was asked to empty itself just before, the new value is lost. MsgID 16 comes again within 15 s, MsgID 100 does not.

Not in this task: finding 1, what happens when Push setpoint is switched off while SAT runs. That is a question for Sergeant D.

Build number 919, otgw-dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Finding 2: a TT= or TC= that does not fit in the queue is not answered as done, and SAT sends its value again without a change of the target.
- [x] #2 Finding 3: a second TT=0 or TC=0 in master mode without a thermostat sends the zero for MsgID 100 again.
- [x] #3 Finding 4: a TC= in the same pass as GW=2 stays in force or is reported as refused; it is never confirmed and then lost.
- [x] #4 Finding 5: after the switch to gateway mode no waiting write of MsgID 16 or 100 from an override goes to the boiler.
- [x] #5 Finding 6: the answer and the state of the override agree with what really went into the queue.
- [x] #6 Finding 7: a command that comes after a request to empty the queue is not lost, also when it takes the place of a waiting one.
- [x] #7 Each of 1 to 6 has a host test on the real code that is red on the old code and green on the fix.
- [x] #8 The tests of TASK-3571 and TASK-1728 are green, and the PIC and OT-Direct gateway mode behave as before.
- [x] #9 evaluate.py --quick shows no new FAIL.
- [x] #10 Bench on an OTGW32 in master mode without a thermostat: TT= and TC= still write MsgID 16 and 100, and TT=0 ends that, also when it is sent twice.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, otgw-dev, beta.932. The six findings (2 to 7) of the review of 3d29236ce are repaired. Finding 1, what happens when Push setpoint is switched off, is a question for the SAT behaviour and has no code here.

Criterion 1: a TT= or TC= needs room for MsgID 16 and MsgID 100 together. Without room nothing changes, the command gets no answer, and SAT does not note its value as sent, so the next step sends it. Criterion 2: TT=0 and TC=0 in master mode without a thermostat send MsgID 100 = 0 every time (ADR-360, addition of 2026-12-25); with a full queue that frame follows as soon as there is room. Criterion 3: the port of the thermostat closes before a TT= or TC= after GW=2 or GW=R is judged, so the override stays in force. Criterion 4: at the switch to gateway mode a waiting MsgID 100 is dropped too (ADR-376). Criterion 5: one function checks the room for both frames and refuses or takes the whole override. Criterion 6: a new command never takes the place of a frame from before a request to empty the queue.

Red on the code before it (64ec2a4ff), all by assertion, 0 errors: 12 of the tests in tests/test_otd_override_queue_3860.py and 3 in tests/test_otd_mode_switch_queue_reset.py, exactly the expected set. The control tests are green there. Green on this code: test_otd_override_queue_3860.py 19 green, with 13 wrong variants that are each noticed, and test_otd_mode_switch_queue_reset.py 11 green.

Tests of TASK-3571 and TASK-1728 on this code: test_otd_master_override_write_3571.py 16 green, test_otd_master_dial_3571.py 16 green, test_otd_late_thermostat_1728.py 38 green. Gateway mode and the answers of the PIC: test_otd_tt_pic_parity.py 52 green, test_otd_pic_float.py 19 green, test_otd_gateway_alt_slots.py 14 green, 1 skipped, test_override_reply.py 4 green.

A second reader went through the change (Opus, read only) and found no lost or doubled frame and no flag that stays on. Limits that stay, all rare: (a) a command that waits as text for the loop is answered as queued; when the queue is full at that later moment, SAT is not told until its target changes. (b) A MsgID 100 = 0 that waits is dropped by GW=R and at the end of the simulation; a second TT=0 sends it again. (c) BS= in master mode with a full queue is still answered as done; TASK-3862 (beta.933) repairs that. (d) When the push at a restart is refused, a dial change on the thermostat before the first step of SAT is not taken over, because no TC= was sent since the start. (e) A boiler that answers every write of MsgID 100 with Unknown-DataID gets that MsgID left out of the polling after three of them, until it gives another answer.

Size, from one measuring build of the whole row up to beta.933 on 2026-12-25 (never flashed), against beta.923+6454054: image 2365728 B against 2362960 B (+2768 B), static RAM 221788 B against 221768 B (+20 B). None of those 20 B are for this task: it adds no variable. Not done: no run on a unit (criterion 10). No tick in this note.

2026-12-26 otgw-docs, evidence opened and read. #1: tests/test_otd_override_queue_3860.py, red on the old code and green on the new code, also for the part that SAT sends its value again. Bench on an OTGW32 in master mode, no boiler, no thermostat, SAT off, 2.0.0-beta.934+888ed60: with a full queue TT=20 gets no answer; on beta.923 the same script got "done". Evidence: OTGW-field-data/_builds/2.0.0-beta.934+888ed60.md, line of 02:35, and OTGW-field-data/bench-76/2026-12-26/934/queue_full_934.log.

#10: bench on the same OTGW32 with 2.0.0-beta.934+888ed60, master mode, no boiler, no thermostat, SAT off. TT=20 writes MsgID 16 (1400) and MsgID 100 (0303); the first and the second TT=0 both write MsgID 100 0000. TC=20 writes MsgID 16 (1400) and MsgID 100 (0101); the first and the second TC=0 both write MsgID 100 0000 and nothing to MsgID 16. Old side: on beta.923 the second TT=0 wrote nothing; for TC=0 the old side was not run on a unit. Evidence: OTGW-field-data/bench-76/2026-12-26/934/queue_full_934.log and tc_twice_934.log, ledger lines of 02:35 and 02:51.

2026-12-26 otgw-docs, evidence opened and read. On dev in 814182a8b. On dev ca59902ce: tests/test_otd_override_queue_3860.py 19 green (run by otgw-docs) and tests/test_otd_mode_switch_queue_reset.py 11 green. On the code before it 12 and 3 red, by assertion (OTGW-field-data/_comms/rc3-net-20261225/results/q5, old932). One of the 12, test_3_a_new_override_replaces_an_owed_clear, was red without being on the list of expected red tests; it belongs to finding 3.

#2: test_3_a_second_clear_sends_the_flags_again. #3: test_4_an_override_right_after_gw2_is_not_lost. #4: test_5_a_waiting_clear_does_not_follow_into_gateway_mode, test_5_an_owed_clear_does_not_follow_into_gateway_mode. #5: test_6_one_place_refuses_the_whole_override, test_6_a_clear_that_works_is_not_refused. #6: the three red tests of test_otd_mode_switch_queue_reset.py. #7: the red run above covers findings 1 to 6; the number in a test name is the number of the finding, and finding 7 is covered by test_otd_mode_switch_queue_reset.py.

#8, on the source of dev, 2026-12-26 03:19: test_otd_late_thermostat_1728.py 38, test_otd_master_dial_3571.py 16, test_otd_tt_pic_parity.py 52, test_otd_pic_float.py 19 and test_otd_bare_commands.py 5, all green (OTGW-field-data/_comms/rc3-net-20261225/results/on-dev-934). #9: evaluate.py --quick on dev: 0 failed.
<!-- SECTION:NOTES:END -->

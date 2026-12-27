---
id: TASK-3773
title: >-
  OTGW32 master mode: fair turns in the send schedule, so MI= of 800 or more no
  longer stops the boiler reads
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T17:48:36Z'
updated_date: '2026-12-27T05:40:19Z'
field_updated_at:
  status: '2026-12-24T01:28:38.691Z'
  assignee: '2026-12-24T01:28:38.691Z'
  content: '2026-12-27T05:40:19.984Z'
labels:
  - ot-direct
  - firmware
milestone: 2.0.0
dependencies: []
priority: high
type: bug
ordinal: 3732000
workflow_history:
  - at: '2026-12-23T17:49:14Z'
    status: To Do
  - at: '2026-12-24T01:28:38Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T05:40:19Z'
    checked: {ac: [1, 2, 3, 4, 6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-23 18:48, interactive: "ja, maak de twee taken voor het zendplan aan". Step 1 of OTGW-field-data/_comms/plan-slow-sending_2026-12-23.md. Defect: MsgID 0 goes first whenever 800 ms passed (OTDirect.ino:2842-2848), so from MI=800 up nothing else in the table is sent; MsgID 25 stops, and with SAT on SAT hands back after 60 s. Shown on the host with the real scheduleMasterRequest(): MI=795 reads MsgID 25 29 times in 600 s, MI=800, 1000 and 1275 never. Not yet seen on a unit. Speed and intervals stay as they are today; no ADR needed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Of the entries that are due, the one with the largest age divided by its interval goes first, MsgID 0 included; the gap and the intervals are unchanged
- [x] #2 Host test on the real scheduler: at MI=100, 795, 800, 1000 and 1275 every due entry gets its turn; red on the old code from MI=800 up, green on the fix
- [x] #3 SAT start-up and queued commands keep today's behaviour, or the difference is named with numbers in the task notes
- [x] #4 Static RAM does not rise above the limit of the build before it
- [ ] #5 Bench test on an OTGW32 in master mode with MI=1000: MsgID 25 is read again
- [x] #6 The known-issue line about MI= is removed from the release notes of the first beta with the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC 1 stays as approved (coordinator, 2026-12-24). A variant was considered: keep MsgID 0 first, then the 10 s group, then the 60 s group, and let an entry that is a whole interval late go first. It only helps when this task lands without TASK-3774, at MI=100 with today's intervals. With the intervals of TASK-3774 (MI=1000, one frame per second) the approved rule is as good or better: all 95 reads and 10 writes active, longest time for MsgID 0 3 s against 5 s, for MsgID 25 15 s against 21 s. ADR-378 point 1 names the approved rule as well. These are calculations with a Python model of the table, not a run of the firmware. This task lands in one build with TASK-3774.

2026-12-25 11:30, otgw-dev-2: Rebased on dev b9da4d2f2 (beta.883), local on lane/otd-land-3773-3776, not on dev, not built and not run on a gateway: TASK-3773 023018c82 (beta.896), TASK-3774 34e799b94 (beta.897), TASK-3775 ab0f59674 (beta.898), TASK-3776 05d0aac49 (beta.899). Approved by otgw-architect by reading, 2026-12-25 10:05. Host tests on 05d0aac49: 210 files, 209 green, 1 red: tests/test_sat_min_start_setpoint_3269.py, 2 of its 41 tests. The same two are red on dev; that test is behind the firmware (notes of TASK-3269, 11:29). Evidence: OTGW-field-data/_evidence/task-3775-3776/wide/result_05d0aac49.txt.

2026-12-26 otgw-docs, evidence opened and read. On dev in 25996b7d2, no tick. Bench on an OTGW32, beta.923, loopback with SIMULATED answers, 1199 s: longest wait MsgID 0 3.0 s, 25 15.1 s, 28 22.1 s, 17 23.1 s, 18 42.2 s. With MI=1275 MsgID 25 came 15 times in 179 s. That does not prove that the old fault is gone: there was no run of the old build beside it. The task stays open until a field signal of a public beta. Evidence: OTGW-field-data/_builds/2.0.0-beta.923+6454054.md, line of 00:46.

Evidence per criterion, 2026-12-27, collected by otgw-dev-2 and checked in the files by otgw-docs. #1: commit 25996b7d2 in OTDirect.ino, one loop over the table picks the due entry with the largest age divided by its interval, MsgID 0 included. The commit changes no interval and no gap; TASK-3774 changed those later, on purpose. #2: tests/test_otd_fair_turns_3773.py. Old code (0f5e00c20): at 800, 1000 and 1275 MsgID 25 had no turn in 10 minutes. The old code is also red at 795, in a milder form: MsgID 25 came every 20.7 s and a slow entry had no turn in 10 minutes. New code: 6 of 6 green, also on the code of RC4 (f07e5796e). Logs: OTGW-field-data/_evidence/task-3773-3774/redgreen_2300 and _evidence/rc4-full/result.txt.

#3, queued commands. Host test tests/test_otd_slow_sending_3774.py, simulated boiler, one message per second (TASK-3773 and TASK-3774 together). With a command always waiting, the longest time between two turns is 4 s for MsgID 0, 20 s for MsgID 25 with a normal boiler and 44 s with a boiler that answers every value. 15 commands in one go: 11 are sent, 4 are refused because the queue is full; the queue is empty after 20 s. Known exception: with a queue that is never empty, a boiler that answers every value and one lost answer to MsgID 25, the time is 88 s, and SAT hands back after 60 s.

#3, start of SAT, same test: 10 times CS= and 10 times PM=25 in 20 s, all sent. Code before TASK-3774 at MI=1000: 20 messages in 20 s, longest time between two status messages 11 s, MsgID 25 every 4 s at the latest. New code: 36 messages with a normal boiler and 40 with a boiler that answers every value, 3 s and 2 s. Logs: OTGW-field-data/_evidence/task-3773-3774/redgreen_0010, files wt-dev2-slow4_otd_slow_sending_3774_new.log and _before3774.log. This is a computer test, not a run on a gateway with SAT on. Ticked on the decision of the coordinator (2026-12-27, 06:41), because the criterion asks for the difference with numbers in the notes.

#4: beta.896 was never built on its own. The first build with it, beta.923+6454054, has 221768 B of static RAM against a baseline of 224248 B; that is the whole series of changes, not this task alone. #6: the first public beta with the fix is beta.934. The line about MI= stands in the notes of beta.895 and is gone in 934, 999 and 1017; 934 and 999 name the repair.

#5 stays open: the runs that read MsgID 25 were in loopback with simulated answers (longest wait 15.1 s on beta.923 and beta.999), and loopback cannot show the old fault. In master mode without a boiler only MsgID 0 goes out.
<!-- SECTION:NOTES:END -->

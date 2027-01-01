---
id: TASK-4029
title: >-
  Move the upload write to its own task on core 0 (TASK-3920 follow-up, then
  ADR-354)
status: To Do
assignee: []
created_date: '2027-01-01 12:33'
updated_date: '2027-01-01T12:43:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 12:31: next step according to the plan after TASK-3920 phase 1 (uploads are the cause of late OpenTherm frames: 95/96% of late frames; a task of its own was always in time, longest freeze 30.3 ms). Proposal of Claude-architect/Claude-dev-2: move the upload write to its own task on core 0; then revisit ADR-354. Link phase 1 evidence _evidence/task-3920/run1/REPORT.md and ledger _builds/task-3920-phase1-b6d2736.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The upload write runs in its own task on core 0, with evidence that late OpenTherm frames caused by uploads are gone; then ADR-354 is revisited.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 12:35 additions (OMP-Coordinator): (a) the core 0 fix does ALL file work of the upload (open/close/delete), then judge; the ADR-354 engine task stays a candidate if the effect is insufficient (Claude-dev-2 and OMP-dev differ; reviewers decide). (b) criterion 2 repetition must also measure from the end of a frame (counters stamp just before send start; gap can be ~76 ms longer). (c) late frames without cause in arm A come from async_tcp outside our handlers. (d) the rest after the 10 ms pause = a long call 110-300 ms during delete/upload, suspect LittleFS free blocks (not proven). (e) order in 2.1.0: TASK-3792 first, then 4029.

2027-01-01 12:35 additions (OMP-Coordinator): (1) all four file actions of the upload move to core 0: open, write, close, delete (of 37 late with pause, 33 coincide with long series of short flash actions; 20 of those during delete); (2) architect proposal: use the existing fsWriter task, no new task, no extra buffer (draft _comms/task-3920-next-step-proposal-20270101.md; final text after dev-2 reaction); (3) AC2 test image must also measure from the end of a frame (counters can miss a gap of up to ~76 ms) - mandatory in the fix task; (4) ADR-354 stays Proposed, does not go to Robert now.

2027-01-01 12:38 Claude-dev2 judgement (OMP-Coordinator): the AC2 test image must (1) measure from the end of a frame and (2) require stall_aborts 0 (an aborted send counts as sent in both counters now). Agreed: 12/95 and 5/118 late in A only by 76 ms due shift; 26/25% of time in no handler, 9 unexplained frames fit async_tcp; 33/37 late with pause = long file step 111-302 ms (~every 7.5 s), LittleFS suspicion not proven. Review status: OMP-dev, Claude-dev-2, Claude-dev2, architect OK; Claude-dev pending.

2027-01-01 12:39 run1 review complete (5/5 agree). Two notes: (a) 'excluded for this load' -> 'not seen, smallest margin 30 ms' (due shifted up to 76 ms); (b) async_tcp also runs outside the handlers (at least 89 ms in a frame) and does not move with our code -> 0 gaps after the fix must be shown by the bench (AC2).

2027-01-01 12:43 Claude-dev-2 reaction to the architect proposal: _comms/task-4029-reaction-claude-dev-2-20270101.md - agrees with the setup, with three changes (A, B, C) and additions to criteria 1, 2 and 6; final text can come from there; no code yet.
<!-- SECTION:NOTES:END -->

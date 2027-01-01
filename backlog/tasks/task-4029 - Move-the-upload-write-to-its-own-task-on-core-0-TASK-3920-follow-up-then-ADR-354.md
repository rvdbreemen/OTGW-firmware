---
id: TASK-4029
title: >-
  OTGW32: the file writer task does the file work of uploads and deletes, so
  OpenTherm messages go out in time
status: To Do
assignee: []
created_date: '2027-01-01 12:33'
updated_date: '2027-01-01T18:11:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
While files are uploaded to an OTGW32, the web server task writes them to flash on the core of the main loop and with a higher priority. The loop then sends OpenTherm messages too late: 95% and 96% of the late messages in TASK-3920 came from this. The existing file writer task on core 0 does this work instead, and the web server task waits for it, so the loop gets its turn. All file steps move, not only writes (33 of 37 late messages left with a pause had one long file step, often the delete). Not in this task: the settings save, the ADR-354 engine task, the file list and other reads. Evidence: _evidence/task-3920/run1/REPORT.md, _evidence/task-3920/check-dev2/README.md, _builds/task-3920-phase1-b6d2736.md. Final text: _comms/task-4029-final-text-20270101.md (architect + Claude-dev-2 agreed).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 10 minutes of uploads and deletes on unit 2 without a boiler, twice: no gap above 1.15 s from start to start and none from the end of one message to the end of the next, and stall_aborts is 0. The same test on the old code gives gaps above 1.15 s.
- [ ] #2 All uploaded files read back equal. A broken upload, a full file system, an upload during a filesystem update, two uploads at the same time and a restart during an upload give no hang and no watchdog restart; an upload that fails gives an error.
- [ ] #3 A settings.ini upload works and its values are there after the restart.
- [ ] #4 The number of uploads in 10 minutes is at least 90 % of that of the old code on the same day.
- [ ] #5 scripts/check_static_ram.py passes, free heap at rest is not lower than before, and the lowest free stack of the writer task is at least 1024 B.
- [ ] #6 Host test of the hand-over: order, error result, refused while paused, and an early wake-up does not end the wait. Red without the change.
- [ ] #7 python evaluate.py --quick shows no new FAIL.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 12:35 additions (OMP-Coordinator): (a) the core 0 fix does ALL file work of the upload (open/close/delete), then judge; the ADR-354 engine task stays a candidate if the effect is insufficient (Claude-dev-2 and OMP-dev differ; reviewers decide). (b) criterion 2 repetition must also measure from the end of a frame (counters stamp just before send start; gap can be ~76 ms longer). (c) late frames without cause in arm A come from async_tcp outside our handlers. (d) the rest after the 10 ms pause = a long call 110-300 ms during delete/upload, suspect LittleFS free blocks (not proven). (e) order in 2.1.0: TASK-3792 first, then 4029.

2027-01-01 12:35 additions (OMP-Coordinator): (1) all four file actions of the upload move to core 0: open, write, close, delete (of 37 late with pause, 33 coincide with long series of short flash actions; 20 of those during delete); (2) architect proposal: use the existing fsWriter task, no new task, no extra buffer (draft _comms/task-3920-next-step-proposal-20270101.md; final text after dev-2 reaction); (3) AC2 test image must also measure from the end of a frame (counters can miss a gap of up to ~76 ms) - mandatory in the fix task; (4) ADR-354 stays Proposed, does not go to Robert now.

2027-01-01 12:38 Claude-dev2 judgement (OMP-Coordinator): the AC2 test image must (1) measure from the end of a frame and (2) require stall_aborts 0 (an aborted send counts as sent in both counters now). Agreed: 12/95 and 5/118 late in A only by 76 ms due shift; 26/25% of time in no handler, 9 unexplained frames fit async_tcp; 33/37 late with pause = long file step 111-302 ms (~every 7.5 s), LittleFS suspicion not proven. Review status: OMP-dev, Claude-dev-2, Claude-dev2, architect OK; Claude-dev pending.

2027-01-01 12:39 run1 review complete (5/5 agree). Two notes: (a) 'excluded for this load' -> 'not seen, smallest margin 30 ms' (due shifted up to 76 ms); (b) async_tcp also runs outside the handlers (at least 89 ms in a frame) and does not move with our code -> 0 gaps after the fix must be shown by the bench (AC2).

2027-01-01 12:43 Claude-dev-2 reaction to the architect proposal: _comms/task-4029-reaction-claude-dev-2-20270101.md - agrees with the setup, with three changes (A, B, C) and additions to criteria 1, 2 and 6; final text can come from there; no code yet.

2027-01-01 12:44 final text adopted from _comms/task-4029-final-text-20270101.md (architect + Claude-dev-2 agreed): title, description and 7 criteria replaced. Assigned after TASK-3792 to Claude-dev-2. Design notes: existing fsWriter task, no new task/buffer/ADR; criterion 1 decides; gaps left -> ADR-354 with those numbers to Robert.

2027-01-01 14:32 code ready: lane/claude-4029 8c3784d38 (2.0.5-beta.10; code b8a991740; on top of lane/claude-3792 fa9e13511) - do not land before 3792 nor before bench. Tests: new host test 17 OK, old 12 red; 40/41 + 11 files green; evaluate 0; AC6/7 ticked. Bonus fix: last chunk on full disk said 'success', now error. Build-GO given (2 images: normal + measuring image; measuring image outside _builds). Criterion 5: 'before'=2.0.4, decrease vs 21b9378 with number. Limit update + reason after build. Bench request draft _comms/bench-request-4029/REQUEST.md.

2027-01-01 15:28 AC5 baseline corrected -> 2.0.5-beta.7+b6d2736 (not published 2.0.4; it lacks 2516 B beta diagnostics in static RAM, making N look ~1.8 kB less heap; outside this task). Lane tip 4db6b6649 (limit 197744 + reason, flash_allowances TASK-4029.json 720 B ADR-390); bench request ~3h, slot 17:15-~20:15 mind the 21:00 snapshot.

2027-01-01 15:30 bench: start 17:15, expected end ~19:20 (at latest 20:15). Criterion 5 rule: PASS only if the difference N-B is larger than the spread between 2 starts of the same image; otherwise undecided (+ an extra start fits).

2027-01-01 17:58 BENCH NOT GOOD (do not land): criterion 1 RED (1,2,1 late + 2,1,1 aborts; old 73), criterion 4 RED (413/543 = 76%, requirement 90%), criteria 2/3/5 PASS. Diagnosis at Claude-dev-2.

2027-01-01 18:10 Claude-dev-2 diagnosis (4 points): loop waits on the file slot probably at refreshLittleFSFileFlags 10 s / checklittlefshash 60 s; async_tcp outside handlers 91-105 of 117 ms at page send; stall_aborts = own TASK-4030, also exists in old code; 24% fewer uploads = ~350 ms extra wait per round, no extra flash work. Plan a-e; coordinator gave GO for TASK-4030 before a new run; (a) short bench measurement (30 min, O/N, no build) planned with OMP-bench-tester (tonight ~20:00 or tomorrow morning); 8c3784d not to land.
<!-- SECTION:NOTES:END -->

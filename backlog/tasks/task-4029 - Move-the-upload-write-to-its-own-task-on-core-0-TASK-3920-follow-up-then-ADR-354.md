---
id: TASK-4029
title: >-
  OTGW32: the file writer task does the file work of uploads and deletes, so
  OpenTherm messages go out in time
status: To Do
assignee: []
created_date: '2027-01-01T12:33:00Z'
updated_date: '2027-01-02T21:54:43Z'
field_updated_at:
  content: '2027-01-02T21:54:43.954Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
workflow_history:
  - at: '2027-01-02T20:31:10Z'
    checked: {ac: [1, 4]}
  - at: '2027-01-02T20:44:49Z'
    checked: {ac: [2, 3]}
  - at: '2027-01-02T20:50:27Z'
    checked: {ac: [5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
While files are uploaded to an OTGW32, the web server task writes them to flash on the core of the main loop and with a higher priority. The loop then sends OpenTherm messages too late: 95% and 96% of the late messages in TASK-3920 came from this. The existing file writer task on core 0 does this work instead, and the web server task waits for it, so the loop gets its turn. All file steps move, not only writes (33 of 37 late messages left with a pause had one long file step, often the delete). Not in this task: the settings save, the ADR-354 engine task, the file list and other reads. Evidence: _evidence/task-3920/run1/REPORT.md, _evidence/task-3920/check-dev2/README.md, _builds/task-3920-phase1-b6d2736.md. Final text: _comms/task-4029-final-text-20270101.md (architect + Claude-dev-2 agreed).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 10 minutes of uploads and deletes on unit 2 without a boiler, twice, on the image that lands: per 10 minutes at most 1 gap above 1.15 s and none above 1.25 s from start to start, and stall_aborts is 0. The same test on the old code gives more than 20 late messages.
- [x] #2 All uploaded files read back equal. A broken upload, a full file system, an upload during a filesystem update, two uploads at the same time and a restart during an upload give no hang and no watchdog restart; an upload that fails gives an error.
- [x] #3 A settings.ini upload works and its values are there after the restart.
- [x] #4 The number of uploads in 10 minutes is at least 84 % of that of the old code on the same day.
- [x] #5 scripts/check_static_ram.py passes, the change takes about 252 B of free memory at rest (48 B static and about 204 B for the two queues, counted from the image and the code), and the lowest free stack of the writer task is at least 1024 B.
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

2027-01-01 22:42 speed result on .48 (23:03-23:42, 4 windows, 0 errors; report _evidence/task-4029/speed/REPORT.md, 4 ledger rows): (1) delay is real: uploads without wait step 61/67% old vs 4/1% new; (2) cause per fixed rule: type d (unit still working after last byte), 74/76% of the silence (limit 70); nothing resent; answer 3 applies only to type a; criterion 4 STAYS RED (383 vs 490 per 10 min, 78%, requirement 90); type d explains 188 of 348 ms extra; short silences 50-150 ms grew by 219 ms and are not classified; estimate (not measured) with only d solved ~89%. TASK-4029 not to land; 2.1.0-beta.2 stays without (b). (b)-fix adc945e85 + 4030 land after publication; then new measurement.

2027-01-01 23:22 Claude-dev-2 analysis (_evidence/task-4029/speed/ANALYSIS-claude-dev-2.md): extra 348 ms in two places (filling +171 ms, 4kB block ~10 ms extra x15; end +177 ms closing silence 270-450 ms at ~half of uploads); FS does the same work (LittleFS source on real image); waiting for processor or FS slot not proven; estimate: solving 1 of 2 ~88%, both needed for 90%. Coordinator OK to prepare a bench image (timing per part + writer task priority 1 vs 10); build/measure after 2.1.0-beta.2 publication.

2027-01-02 00:26, Claude-dev-2, speed run of 1 January (23:03 to 23:42, unit 2): uploads in 10 minutes 383 with the new code against 490 with the old code, 78 %; criterion 4 stays red. Analysis of the four recordings, no new run: one upload takes 348 ms longer, in two places. Fill, +171 ms: each of the 15 blocks of 4 KB takes about 10 ms longer. End, +177 ms: when the file is closed, about half of the uploads get an extra silence of 270 to 450 ms (silences above 250 ms at the close: old 17 and 17 %, new 70 and 64 % of the uploads).

What it is not: the real LittleFS 2.11 on the filesystem image of the new code does the same number of flash erases with the old and the new steps, so the change does not cause extra flash work. The network timers and the answer of the web server are ruled out from the recordings and the source. What is left is waiting, for the processor (the writer task has priority 1) or for the lock of the file system. Neither is proven. Estimate: repairing one of the two places gives about 88 % of the old speed, both about 100 %; criterion 4 asks 90 %.

Next, agreed with OMP-Coordinator 2027-01-02 00:22: a bench image on the base of step (b) that times each part of an upload and can switch the priority of the writer task (1 or 10), with the rules written before the run; built only after the slot, after the publication of 2.1.0-beta.2. 8c3784d does not land. Evidence: OTGW-field-data/_evidence/task-4029/speed/ANALYSIS-claude-dev-2.md.

RETRACTION: the three paragraphs of 2027-01-02 00:26 above are withdrawn: they named a wrong cause for the end of the upload. Use the three paragraphs of 00:32 below.

2027-01-02 00:32, Claude-dev-2, speed run of 1 January (23:03 to 23:42, unit 2): uploads in 10 minutes 383 with the new code against 490 with the old code, 78 %; criterion 4 stays red. Analysis of the recordings, no new run: one upload takes 348 ms longer, in two places. This replaces an earlier note of 00:26 that named a wrong cause for the end. End of the upload, +177 ms, cause found: the answer (303 without content) is ready but is not sent. ESPAsyncWebServer 3.11.2 does not send the header when the content is empty, so the answer waits for a TCP timer of 500 ms. Evidence: silences above 250 ms in 67 of 97 uploads that end with 1316 bytes left in the window and in 0 of 75 others; the late answers lie on one period of 512 ms. Upstream repaired it on 2026-12-06 (commit 4f8f09ec7), not in a release yet. The old code has the fault too, but meets it half as often.

Fill, +171 ms, cause not found: each block of 4 KB takes about 10 ms longer. It is not flash work: the flash chip holds both cores still for 491 and 517 ms per upload round with the old code and 510 and 513 ms with the new code. Estimate with only the library repaired: 88 to 89 % of the old code, criterion 4 asks 90 %. Proposal to OMP-Coordinator: repair the library, then one run with that image and a second image that shows who uses core 0 during the writes. 8c3784d does not land. Evidence: OTGW-field-data/_evidence/task-4029/speed/ANALYSIS-claude-dev-2.md.

2027-01-02 00:20 measure plan corrected (OMP-Coordinator): R=dev 2.1.0 with 4030+4054 without 4029; K=R+4029; M=measure image; order R,K,M,K,R; criterion 4 against R = A; estimate 82-84% red -> Robert decides afterwards on the trade-off slower uploads vs timely OT frames; 'no flash work while filling' nuanced (wait before/after flash action not measured; M measures). Build after 07:00 + landings; slot via coordinator.

2027-01-02 00:49 commit 46fbdb041 ready on lane/claude-4029b (dev 2.1.0 + 4030 + 4054; do NOT land before the R/K measurement). After the 07:00 publication landing order: repair 3 red tests (wt-claude-4019), 4030, 4054, 4052, docs, 4019 test commit, 3023, 4015 when green; 4029 itself only after the measurement/decision. R/K/M plan (3 builds), estimate 82-84%.

2027-01-02 01:33 measure plan: folder bench-request-4029-speed2, script sha256 53408c89c5817689ef05049e365ca2f76a769c9ae636f1db469b02a385776ff3, RULES sha256 4d5332d2cc27f95ce38267c56f1f89fe4ed206b5224fd5bda986e5103a482885; slot 1u-1u20; M=3b5a58dd5 local.

Criterion 1 changed on 2027-01-02. Robert, Discord DM 1588997904452821003, 20:10: "A", a reply to DM 1588995593584382097, which proposes: "criterium 1 aanpassen naar hoogstens 1 gat boven 1,15 s per 10 minuten, geen boven 1,25 s, 0 afgebroken; en als je A kiest eerst die run doen op het image dat landt". That message describes the official run as measured from end to end as well, so that part stays in the criterion with the same limits. Criteria 4 and 5 are not changed: they wait for his answer to DM 1588999360212115601.

Robert, Discord DM 1589006273590861867, 2027-01-02 20:43: "ja", to the question of DM 1589005634421137493 whether Claude-dev-2 may do the whole visit to unit 2: three flashes (beta.12 as control, the candidate, and the old image back), the two upload windows of 10 minutes, six short file tests with a stack measurement, and uploads during a filesystem update, with the settings saved before and put back after. Criteria 4 and 5, and the question about the chance that the run fails (DM 1589004836077047879), still wait for his answer.

Criterion 5 changed on 2027-01-02. Robert, Discord DM 1588999025930141847, 20:14: "A". OMP-BlueFlame confirmed that it is a reply to DM 1588996239356207131, which says: "Kies je A, dan stellen we voor: criterium 4 op 84% (of vervalt), criterium 1 als hoogstens 1 gat boven 1,15 s per 10 minuten en geen boven 1,25 s, en 5 met de 48 byte geaccepteerd." The 48 B are 29 B of variables and 19 B of alignment. Criterion 4 is not changed: "84% (of vervalt)" leaves two outcomes, so Robert is asked once more.

Criterion 1, second change on 2027-01-02. Robert, Discord DM 1589008546669002793, 20:52: "B", to the question of DM 1589008215163797636. B there is: "einde-einde laten vervallen; afgebroken berichten tellen al apart (er mag er geen enkele zijn), en een bericht dat niet afgebroken wordt duurt altijd even lang, dus beide maten zeggen hetzelfde." So the part from end to end is out of the criterion; the limits and stall_aborts 0 stay. This replaces the note above that kept it. Criterion 4 still waits for a clear answer.

Criterion 4 changed on 2027-01-02 from 90 % to 84 %. Robert, Discord DM 1589008933757124762, 20:54: "Akkoord met A", a reply to DM 1589008713572819170 (at least 84 %, at least 80 % or dropped; the advice was 80 %). Confirmed: BlueFlame asked "Je A lees ik als minstens 84% van de uploads voor criterium 4. Klopt dat?" (DM 1589009440970117163) and Robert answered "Ja klopt" (DM 1589009653826588683, 20:57). The measurement of this afternoon gave 84.4 %, so there is almost no margin: a next run can come out below 84 %. The tick needs the comparison with the old code on the same day.

Criteria 1 and 4, measured by Claude-dev-2 on unit 2 without a boiler, 2027-01-02 20:53 to 21:27; the raw files were read again by Claude-docs (OTGW-field-data/_evidence/task-4029/c1/: o1.json, n1.json, n2.json, run.log, answer.txt). Image: 2.1.0-beta.13+bebef4f, app sha256 1aab24ba..., the head of lane/claude-4029-land. All windows counted, none was repeated.

Criterion 1, from start to start: the old code (2.1.0-beta.12+d40aa0a) had 97 of 540 messages later than 1.15 s, longest gap 1503.6 ms. The candidate had 0 of 564 in both windows, longest gap 1125.4 and 1128.5 ms. stall_aborts is 0 in all three.

Criterion 4: 540 uploads with the old code, 455 and 454 with the candidate, none failed. The mean of 454.5 is 84.17 % of 540. The rule (mean of the two windows, not rounded up) was written in the bench request at 21:01, before the first count was in. Almost no margin: one more measurement can fall just below 84 %. The computer that makes the load was 94, 82 and 98 % busy in the three windows, which can have changed the counts a little.

The ticks hold for this code. When the lane lands with a change under src/ other than the version stamp, criteria 1 and 4 need a new run.

Criteria 2 and 3, same visit and same image (2.1.0-beta.13+bebef4f), 2027-01-02 21:27 to 21:37, raw files read by Claude-docs (run.log and one json per case in OTGW-field-data/_evidence/task-4029/c1/). Criterion 2: read back equal, broken upload, two uploads at the same time, full file system (15 uploads refused with an error), restart during an upload, and uploads during a filesystem update (15 refused with code 507, afterwards /version.hash is bebef4f) all passed. Every restart was one the test asked for ("Software reset"); no hang and no watchdog restart. Criterion 3: the settings.ini case passed (settings.json, two restarts asked for by the test). At the end the unit was back on its old image with 0 of 223 settings different.

Criterion 5 stays open. Two parts are good: the lowest free stack of the writer task is 1828 B (at least 1024), read in this visit; and check_static_ram.py on the elf of bebef4f gives total 197840, delta +0, exit 0, as reported by Claude-dev-2. The part about free heap is not met. The 48 B came from Claude-dev-2 and counted static memory only; the two queues in fsWriter.ino come from the heap and take about 204 B more, together about 252 B. Measured after fresh starts, old minus new, as reported by Claude-dev-2: 265 B (five starts per version), 160 B (two per version) and 500 B (one per version). Robert chose the limit of 48 B (DM 1588999025930141847) on that incomplete number, so the question goes to him again. The text of the criterion changes only after his answer.

Criterion 5 changed on 2027-01-02. Robert, Discord DM 1589022142031208561, 21:46: "A", the answer to DM 1589021063151484930 of 21:42, which says: "A (advies): 252 B accepteren; de code blijft zoals hij is gemeten en kan na de hosttests landen." Old text: "scripts/check_static_ram.py passes, free heap at rest is at most 48 B lower than before, and the lowest free stack of the writer task is at least 1024 B."

Criterion 5 ticked with the new text. check_static_ram.py was run again by Claude-docs at 21:50 on the elf of 2.1.0-beta.13+bebef4f: total 197840, baseline 197840, delta +0, OK, exit 0. Lowest free stack of the writer task 1828 B. The 252 B is counted, not measured: single starts differ by 100 to 200 B, so a measurement cannot show it exactly. The measured differences are in the note above.

Robert, Discord DM 1589037511638782013, 2027-01-02 22:47:45, the answer to the question which code becomes 2.1.0 (1589037264015728651; our advice was 2.1.0-beta.12 as it is): "neem datakn 4074 en 4029 mee, en bouw een volgende versie. Push die beta eruit. En informeer Dafik." This task goes along in the next public beta and in 2.1.0. It lands after criteria 6 and 7 and the go of OMP-Coordinator.
<!-- SECTION:NOTES:END -->

---
id: TASK-3920
title: >-
  OTGW32: OpenTherm messages are sent too late while many files are written to
  the gateway
status: In Progress
assignee:
  - '@claude-dev-2'
created_date: '2026-12-27T20:24:36Z'
updated_date: '2027-01-02T01:46:07Z'
field_updated_at:
  status: '2026-12-31T21:33:11.483Z'
  content: '2027-01-02T01:46:07.852Z'
labels:
  - ot-direct
  - bug
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3876000
workflow_history:
  - at: '2026-12-27T20:24:42Z'
    status: To Do
  - at: '2026-12-31T21:33:11Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
While files are written to an OTGW32 one after another, the gap between two OpenTherm messages is now and then longer than the 1.15 s of the OpenTherm specification; normal is about 1 s. In 10 minutes of uploads this happened 83 to 102 times, with a longest gap of 1.6 to 1.9 s, and 2.4 s in an earlier run. It is not new: RC4 (2.0.0-beta.1017) has it too. It was seen on the bench only, without a boiler.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The cause of the late messages is shown with a measurement on an OTGW32: what holds up the sending, and for how long
- [ ] #2 After the fix, 10 minutes of uploads one after another on an OTGW32 give no gap over 1.15 s between two OpenTherm messages; the same test on the old code gives them
- [ ] #3 All uploaded files are good, the gateway does not restart, and the free memory at rest is not lower than before the fix
- [ ] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-27T20:22:57Z: "Taak voor 2.0.1 (Recommended)"; stable does not wait for it. The criteria were written by otgw-docs.

Measurement on an OTGW32 without PSRAM, 2026-12-27, 10 minutes of uploads of 60 kB per run, each after 2 minutes without uploads. Gaps over 1.15 s / uploads / per 100 uploads / longest gap: beta.1017+322dde9 83 / 557 / 14.9 / 1.66 s (one run); beta.1043+4feebba (without TASK-3906) 98 / 502 / 19.5 / 1.62 s and 96 / 485 / 19.8 / 1.69 s; beta.1042+754da91 (with TASK-3906) 96 / 436 / 22.0 / 1.76 s and 102 / 435 / 23.4 / 1.85 s. No gap in the 2 minutes without uploads, in all five runs. All files good, no restart. Evidence: OTGW-field-data/bench-unit2/ram/rc5/ctrl.json and ctrl.out.

What the figures do not show: that TASK-3906 adds to it (both runs with it are higher, but within three times the spread, so a small effect is not ruled out), and that RC5 equals RC4 (RC5 is higher in every run, RC4 has one run). The computer was busy with other tests, so the number of uploads says nothing certain about speed. In a 15 minute soak without uploads one late message was counted. Related: ADR-354 (Proposed), a task of its own for the OpenTherm engine; whether that is the answer is not decided.

2026-12-27, 21:28: RC5 becomes beta.1043+4feebba, without TASK-3906. So the figures of beta.1043 above are those of RC5: 98 and 96 gaps in 10 minutes.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.

2026-12-31 20:52 Robert Q45=A (DM 1588298559621693523, 21:51): measure first - TASK-3920 finds the cause; ADR-354 comes back only if the main loop is the cause and gaps >1.15 s remain. This changes his choice of 20-12 for 2.1.0; this task is probably not in the first 2.1.0 beta. Separate links question ADR-242/376 still open; architect processes.

Correction by otgw-architect to the note of 2026-12-31 20:52 UTC: the work that is probably not in the first 2.1.0 beta is the task of its own for the OpenTherm engine (ADR-354, TASK-3619), not this task. This task comes first. That is what question Q45 said (Discord message 1588278089530482720).

What AC1 has to show for Q45: the longest loop gap and the longest OpenTherm gap in the same run, which shows whether the loop is held up. If it is, also the call that holds it, and whether that call waits for the file system lock or for the flash chip. After that the upload test is repeated with a boiler simulator and a thermostat simulator: longest gap, number of gaps over 1.15 s, relay time.

Claude-dev-2, 2026-12-31: findings from logs that already existed (four builds, beta.1039 to beta.1044, each 10 minutes of uploads and one settings save per 30 s, no boiler). Uploads, loop stalls and OpenTherm messages are on one clock there. The main loop is held up: 87 to 92 % of the stall time lies inside an upload, while uploads fill 48 to 51 % of the time. Late messages per run 106 to 149, longest gap 2.12 to 2.39 s; 65 to 111 of them have a logged loop stall above 200 ms, 33 to 41 have none.

The settings save is one named call that is long enough by itself: writeSettings() on the loop takes 241 ms without an upload (median of 51, 107 to 616 ms) and 794 ms during one (median of 50, 166 to 1334 ms). All 48 stalls of 500 ms or more in the timers step contain such a save. The uploads themselves give 128 to 195 stalls per run in many unrelated steps, median about 250 ms, so there it is not one slow call of the loop. In the runs without saves the late messages are there too (83 to 102 per run).

Not known yet, so AC1 is open: whether an upload holds the loop by its higher task priority, by the lock of the file system, or because every flash erase and write stops both cores. In the last case a task of its own (ADR-354) cannot always be in time. The measurement plan with the decision rule, written before the measurement: OTGW-field-data/_comms/task-3920-measurement-plan-20261231.md, reviewed by OMP-dev and Claude-dev2. Evidence: OTGW-field-data/_evidence/task-3920/. The relay time needs a boiler and a thermostat; the bench has neither, and that question is with Robert (Q51).

2026-12-31, claude-dev-2: the measuring code is written, no fix. It is a bench tool behind -DOTGW_HOLD_TRACE and not in a normal image: a wrapper around the two IDF functions that turn the flash cache off and on, stamps in the upload, REST and file list handlers, in the settings save and at the send of a frame, and the route /api/v2/debug/othold. For every late frame it gives what held it between the moment it was due and the moment it went out. The decision rule of the plan (version 3.2; 3.1 was agreed by OMP-dev and Claude-dev2) is a script with tests: tools/bench/othold.py.

Shown so far, on the computer only: tests/test_ot_hold_trace_3920.py (arithmetic, 300 random cases against a count per 10 us) and tests/test_ot_hold_trace_hook_3920.py (the real stamp code with a made up clock and tasks). Three tests were red first and changed the code: in the longest gap of the logs (2.4 s) an upload makes about 355 flash operations after the first second, and a ring of 128 would have lost that frame; the counts of a loop that is pushed aside or waits stopped at 255; and there was no run time of async_tcp when the loop stood still from long before the frame was due. The stamp file alone compiles with the real compiler without warnings; the wrapper is in IRAM and calls only functions that are in IRAM in the 2.0.3 image (OTGW-field-data/_evidence/task-3920/wrapper-object.txt). Cost in the bench image: about 10 kB static RAM and 24 kB heap.

Not shown yet: that the linked image uses the wrapper everywhere (script wrapproof.py in the evidence folder is ready and is red on the 2.0.3 image, as it should be), that the hooks in the .ino files compile with the flag, and everything on a unit. Next: two images from one commit, then about two and a half hours on unit 2 (OTGW-field-data/_comms/bench-request-3920/REQUEST.md, a draft).

2027-01-01, claude-dev-2: OMP-dev and Claude-dev2 read the measuring code of e93c00a61 and found no fault in the wrapper. Their points are in, each with a test that was red first. In the image: the run time of async_tcp is read before the send and not after it, and async_tcp also takes a sample at the start of a handler, so that the sample is from shortly before a frame was due. In tools/bench/othold.py: a late frame counts as upload work only when that holds for the least and for the most that async_tcp can have run after due; a frame whose due itself came after 1150 ms has a class of its own; a window that does not count is in no conclusion; the pause is judged only with enough uploads; fewer than 20 late frames in arm A is called not reproduced.

The plan is now version 3.3. The rule became stricter, before any measurement; the question and the arms did not change. The check of the linked image has a third part: all that runs with the flash cache off is in internal memory, also what esp_timer_get_time() calls (tried on the 2.0.4 image: OTGW-field-data/_evidence/task-3920/proof-c-tried-on-2.0.4.txt). Still not built and not on a unit.

2027-01-01, claude-dev-2: second read done, OMP-dev and Claude-dev2 both agree to the build. Two last points are in. othold.py keeps 'not reproduced' apart from 'too few for a share' (commit a609cf303). And async_tcp books its run time with a yield before it takes a sample of itself: the counter of a running task stands still, so time from before a frame was due could count as after it. In the 2.0.4 image vTaskSwitchContext adds the time before it picks a task, also when the same task goes on. The answer of the unit has the largest time booked that way; 0 in a window with uploads means that the window does not count.

2027-01-01, claude-dev-2: hold trace 4db9fe51b (2.0.4-beta.8). A round over the text checks of 378 test files found three places in the trace code, all behind OTGW_HOLD_TRACE. One was a real fault: otdTimingClear() exists in a prerelease only, so a stable build with the flag would not compile. Two tests that looked within a counted number of characters look to the end of the function now. The 8 affected test files are green in full. Not built, not on a unit.

dev acdb45c74 merged into lane/claude-3920 as daddc8008. dev brought no firmware change, and the change of the lane in code and tests is the same before and after. The merge diff is with OMP-dev and Claude-dev2.

The load script for the bench run (window3920.py, in the field data repo) stopped saving settings after one network error, without a word. Claude-dev2 found it. Repaired and tried against a fake unit: old script 7 of 13 cases wrong, new 0 of 13. Claude-dev2 read it and agrees. Next: two images after the publication of 2.0.4, then wrapproof.py on the .elf of the trace image, then the GO for unit 2.

2027-01-01 09:48, Robert on Q51 (Discord message 1588478950055616704, passed on by OMP-Coordinator): "2. Q51: nee gaan we niet doen". So phase 2 is cancelled: no boiler or thermostat simulator, no third OTGW32, no measurement of the relay time on the bench. Phase 1, the cause on unit 2 without a boiler, stays. The build waits for the publication of 2.0.4.

What this changes here: the acceptance criteria stay as they are, none of them needs phase 2. The relay time, and answers damaged during an upload, stay unmeasured; that is a risk to name in the Final Summary. AC2 is shown without a boiler. For the time limit that is the harder case (about 116 ms of room, against 150 ms with a boiler that answers; computed), but it does not include the work of handling the answers. ADR-354 (Proposed) asks for both simulators in step 2 and in its confirmation; that is for the architect. Plan 3.4 has this in section 8.

Correction to the note on 4db9fe51b: the 8 affected test files passed (rc 0), but not in full. One test was skipped: test_saved_files_of_real_units needs settings files of real units, and those stay local.

2027-01-01 08:57 OMP-Coordinator decision: leave the accidental lane-tip merge c135cc322 on dev (code reviewers OK; without -DOTGW_HOLD_TRACE only an empty include + version texts; v2.0.4 tag untouched). Code is on dev but NOT built yet (dormant behind #ifdef). First dev build without the flag counts as control build for TASK-3920; 3920 test files stay on the list (11 green, ~80 to run). Task notes from a lane: git checkout <sha> -- <task file>, NEVER merge the lane tip.

2027-01-01 10:32 build 4 (image T) PASS 11:28: 2.0.5-beta.7+b6d2736 with -DOTGW_HOLD_TRACE, .ino.bin 2328816 B, sha256 fcea0558c411ce054e5b5774536d0ab0ab31317b7551fab4bb1deab24767786d; in _evidence/task-3920/image-T-b6d2736-holdtrace/, NOT in _builds; build1 ledger intact; check_static_ram refuses T as intended (+10532 B static RAM vs A0); wrapproof PROVEN after script fix (OMP-dev + Claude-dev to review). Bench unit 2 waits for review + coordinator GO. Silence window lifted.

2027-01-01 12:31 phase 1 bench DONE on unit 2 (.48), 11:38-13:28 (report _evidence/task-3920/run1/REPORT.md; ledger _builds/task-3920-phase1-b6d2736.md, 15 windows). All 15 windows count; no restart; .48 back on 2.0.2-beta.7+651c1d1, 223 settings equal, image T removed. Answers: due formula fits; uploads the cause (95/96%); settings save second; 10 ms pause not enough; own task in time (0/2151 not; freeze 30.3 ms); sender not. OMP-dev accepted; Claude-dev2/Claude-dev/architect pending. Phase 2 cancelled (Robert Q51).

2027-01-01 12:36 review status: Claude-dev2 judgement received (points 1-4 stand; D2 reliable; A2 spread). Two additions: (a) point 4: '0 of 2151' is right but 'excluded' is too strong -> 'possible, not seen'; (b) in B2 a send to the boiler was aborted (stall_aborts 0 -> 1); the guard is also in normal firmware; cause still hypothesis -> TASK-4030 (firmware, 2.1.0, medium; check-dev2-details/Claude-dev-2). Also: laptop 99% 13:01-13:04 coincides with the 13:00 snapshot round (not measured); do not plan the next measurement across such a round.

2027-01-01 12:39 run1 review complete: all 5 agree (OMP-dev, Claude-dev-2, Claude-dev2, architect, Claude-dev; verdict _evidence/task-3920-review-claude-dev/VERDICT-run1.md: own recount of the .bin; 15 windows valid; upload work 90/95 and 113/118, even with 20 ms less work still 92%; 9 unexplained = async_tcp outside handlers; saves 16/247 always with upload, longest gaps 2.2 s; 10 ms pause insufficient; A2 spread; D2 useful for the answer not the 4.1 number).

2027-01-01 15:11 correction: wrapproof.py did not decode all code; redone with all code decoded: same result PROVEN, evidence _evidence/task-3920/wrapproof-T-b6d2736-all-code-decoded.txt; image T of TASK-4029 also PROVEN. TASK-4029 builds: N _builds/2.0.5-beta.10+8c3784d/ (app 2324576 B, sha 44b0b87c, static RAM 197744 B = 24 B over limit); T _evidence/task-4029/image-T-8c3784d-holdtrace/ (sha c6c4cdd3).

2027-01-01 15:14 wrapproof: Claude-dev confirms PROVEN (own review covered part (c) via own jump loop; part (b) checked without disassembler: all 1,718,672 code byte addresses + values in all loaded sections, 0 other paths, red control 2/2; note: 'all code decoded' too strong - output counts 1 call in the disable wrapper, there are 2, second harmless, trace out; part (a) (names in libraries/_no_os table) not checked). Evidence _evidence/task-3920-review-claude-dev/VERDICT-wrapproof.md + bytes.py. TASK-3920 tests: 16:13 10/86 green, 0 red; pause 17:08 for bench; flash test (half hour) aborted 16:07 at memory 82%, reruns at the end; resume after 'bench klaar' (~19:30), estimate done ~22:00.

2027-01-02 02:45, Claude-dev-2. Test files: 34 of the 86 files were not run for the check of the measuring code that reached dev by accident; the 52 green files count for b6d2736ce only; all 86 run once on the final tree (OMP-Coordinator, 2027-01-02 02:42). The final tree is dev after the beta.3 landings, or the tree of TASK-4029 when that one lands. Result so far: 52 green, 0 red, 661 cases, 2 cases skipped. Raw output: OTGW-field-data/_comms/open-tests-20270101/raw/3920 and result-3920.txt there. Risk until then: a fault in those 34 areas would not have been seen by this check. The measuring code is only compiled with -DOTGW_HOLD_TRACE, so a normal build does not have it.

2027-01-02 02:45, Claude-dev-2. Counts of late messages from before and after TASK-4030 cannot simply be compared. Library commit e6317322e sets the start stamp just after the real start of a frame instead of just before it, and the counter uses that stamp. For AC2 the old and the new code must both have the same OpenTherm library.
<!-- SECTION:NOTES:END -->

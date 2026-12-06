---
id: TASK-3046
title: >-
  Retire diagRec in 2.0.0: the telemetry recorder's local ring serves
  /api/v2/diag/recording (ADR-268)
status: Done
assignee: []
created_date: '2026-11-25T05:40:00Z'
updated_date: '2026-12-06T22:44:11Z'
labels:
  - tooling
  - diag
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1152000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-268 (Accepted by Robert 2026-11-25, supersedes ADR-213 and ADR-214): diagRec is removed in full in 2.0.0, in the same change that brings the remote telemetry recorder's local ring (RecRing.h, OTGWMIX1 format; PSRAM 1.5 MB, 8 KB heap without PSRAM) into the normal build. /api/v2/diag/recording* keeps its paths and status keys and is served from the new ring. Today diagRec is referenced in MQTTstuff.ino (:847, :2070, :2127), OTDirect.ino (:1110-1112, :3997), OTGW-Core.ino (:4593, :6130, :6473) and OTGW-firmware.h (:40-42, diagRecorderStuff.h). Readers: scripts/otgw_capture.py (TASK-1964) and scripts/diag_decode.py. Size gate context: TASK-1993, TASK-2980 (A1 99.5 % until 2026-11-29).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every diagRec reference is gone from src/OTGW-firmware (MQTTstuff.ino, OTDirect.ino, OTGW-Core.ino, OTGW-firmware.h, diagRecorderStuff.h): git grep -i diagrec on src/OTGW-firmware returns nothing
- [ ] #2 /api/v2/diag/recording* keeps its paths and status keys and serves the telemetry recorder's local ring: a curl of start, status, download and stop on the bench returns a valid recording that scripts/otgw_capture.py downloads and decodes
- [ ] #3 Bench on .61 (no PSRAM), BEFORE the swap lands on dev: one tester capture with the recorder shows the 8 KB heap ring holds a useful window (minutes of records); the measured window is recorded in the task
- [ ] #4 Flash saving measured: app image size before and after on the esp32-combo build, both numbers and the delta in the task notes
- [ ] #5 Host tests for the recorder path and the REST endpoints are red on the old code where they test the new ring and green on the change; python scripts/run_tests.py and python evaluate.py --quick show no new FAIL
- [ ] #6 The capture tool and decoder (scripts/otgw_capture.py, scripts/diag_decode.py) read the new format, or the task records why no change is needed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-architect verification 2026-11-27 21:xx (D-class triage): proposed as a duplicate of TASK-3132 AC4 (diagRec removed in the same change as the telemetry merge, ADR-268). Not closed: the coordinator decides.

2026-12-06 23:4x otgw-docs, triage (coordinator order 23:31, verdict file triage_verdicts_2026-12-06.json). Facts read on origin/dev 5ebc5caa2: the old DiagRecorder class and diagRecorderStuff.ino/.h are gone from src/OTGW-firmware (git ls-files shows no such file); git grep -i diagrec on src/OTGW-firmware still matches, but only the kept names: sendDiagRecording* in restAPI.ino (the /api/v2/diag/recording paths ADR-268 keeps), the DiagRecordingOn setting (settingStuff.ino:561, :1543, localRecording.ino:23, :29) and the DiagSettingsSection struct. So AC1 as written (git grep returns nothing) cannot pass literally; its intent (the old recorder is removed) holds. Same change is tracked in TASK-2984 (same title) and TASK-3132 AC4 (Done, notes say AC4 holds for the recorder, naming remains).

Recommendation (not a decision, the coordinator decides): close as duplicate of TASK-2984 and TASK-3132 AC4, with the AC1 wording corrected to 'no DiagRecorder class or file; the DiagRecording* names are the kept API'. Not evidenced and not checked by me: AC3 (8 KB heap ring window measured on .61), AC4 (flash delta before and after), AC6 (otgw_capture.py and diag_decode.py read the new format). If the duplicate is not closed, those three need the bench-tester or poc-dev. No status change made.

2026-12-06 23:43 otgw-architect (coordinator order 23:31: 3046 vs 2984, which is live): TASK-2984 is the live task. Its code is on origin/dev: 494a1b7cc 'diag: TASK-2984 retire diagRec', c106c6300 (removed diagRecorderStuff.h/.ino again); git grep -i diagrec on origin/dev 61f95c3f1 finds in src only the web UI element ids (v2.html:844-850, v2.js) and the comment at OTGW-firmware.h:40; restAPI.ino:2133 and :4142 serve /api/v2/diag/recording from the RecRing file (TASK-2984, ADR-268). TASK-3046 (created 2026-11-27, To Do, no commit carries its id) repeats the same scope. AC map: 3046 #1 = 2984 #1 (ticked); #2 = 2984 #3 (open); #3 bench on the no-PSRAM unit = 2984 #6 (open; the old .61 is now at 192.168.88.76); #4 flash saving = 2984 note :47 (beta.404 with the recorder 2,266,576 B, beta.408 without 2,262,624 B, delta 3,952 B); #5 host tests = 2984 #5 (ticked, 'full suite green on 094120bf4'); #6 capture tool and decoder = 2984 #4 (ticked).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
WONT DO: duplicate of TASK-2984, which carries the diagRec retirement (494a1b7cc, c106c6300, ADR-268 Accepted). Every AC of this task maps to a 2984 AC or note (see notes 23:43); the two open ones (endpoints served from the ring, bench on the no-PSRAM unit) stay open on TASK-2984. Closed on the maintainer instruction (Robert, typed 2026-12-06, as quoted in the triage: 'if tasks are no longer relevant, then move them to done, with the text, WONT DO, and give the reason').
<!-- SECTION:FINAL_SUMMARY:END -->

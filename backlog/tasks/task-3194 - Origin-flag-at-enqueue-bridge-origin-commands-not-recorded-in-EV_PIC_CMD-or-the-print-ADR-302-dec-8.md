---
id: TASK-3194
title: >-
  Origin flag at enqueue: bridge-origin commands not recorded in EV_PIC_CMD or
  the print (ADR-302 dec 8)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-02T11:42:00Z'
updated_date: '2026-12-24T12:57:36Z'
field_updated_at:
  status: '2026-12-24T12:56:43.774Z'
  content: '2026-12-24T12:57:36.811Z'
labels:
  - telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1214000
workflow_history:
  - at: '2026-12-24T01:31:07Z'
    checked: {ac: [2]}
  - at: '2026-12-24T10:16:12Z'
    checked: {ac: [3]}
  - at: '2026-12-24T12:56:43Z'
    checked: {ac: [1]}
  - at: '2026-12-24T12:56:43Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of the telemetry flip review (architect second read, 2026-12-02), ADR-302 decision 8 (bridge traffic is not recorded). The flip fixes the direct bridge debug lines and the OT-Direct ring (c201a5e87, dd78ec58b, daaaf3c0f). Open: commands that are queued by addCommandToQueue()/sendPICSerial() carry no origin, so a command whose source is the bridge cannot be told apart in OTGW-Core.ino 4093/4107/4351-4407 (cmdqueue[].cmd prints) and in EV_PIC_CMD (sendPICSerial, 4617-4619). Read in the lane: Classic port 25238 bytes go only to enqueuePICTx() and never reach these lines, so the exposure is limited to paths where a bridge-origin command is converted into a queued command (to be confirmed by the task). Also note: checkCommandResponse (OTGW-Core.ino 4306-4312) prints an unmuted raw PIC line that is not XX: ; this is PIC output, not bridge input, listed for the decision only. Decision needed from the architect whether ADR-302 dec 8 covers queued commands at all.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The test is red as soon as a bridge line is put in the queue, and green on the real code
- [x] #2 Architect confirms in the task notes whether ADR-302 decision 8 covers queued commands and the unmuted checkCommandResponse raw PIC line (OTGW-Core.ino 4306-4312)
- [x] #3 Bench check by otgw-bench-tester on a Classic unit (the OT-Direct half lapsed on 2026-12-24): a command sent over port 25238 does not appear in the remote telemetry stream; after the flip build only
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 22:5x otgw-poc-dev, read at origin/dev d489430fb (nothing run on a unit). FACT: (1) Classic: handlePICSerial() passes the bridge bytes to enqueuePICTx(sRaw, rawLen) only (OTGW-Core.ino ~6942); it calls neither addCommandToQueue() nor sendPICSerial(), so no EV_PIC_CMD and no queue print can carry bridge text. New guard tests/test_bridge_line_never_queued_3194.py (3 tests green; a mutant that queues sWrite fails 2 of them). (2) OT-Direct: the bridge line goes through sendPICSerial() but sets otdBridgeLine (EV_OTD_CMD skipped, debug line muted) and the ring entry carries it (test_otd_ring_bridge_flag_3135.py, TASK-3135). (3) remoteTelemetryEvBridge() writes nothing (RemoteTelemetryDevice.h ~829). So AC#1 has no red case: there is no leak of bridge TEXT to reproduce on the old code; the guard pins the closed state. REMAINING for the architect (AC#2): a) a bridge GW=/SB=/VR=/TS=/IT=/OH=/GA-GB=/LA-LF= makes triggerReadoutForSettingsCmd queue a derived PR=x (EV_PIC_CMD says only that a settings command happened, not its text or value); b) the PIC answer lines (checkCommandResponse raw line, OTGW-Core.ino ~4306) = response direction, same as TASK-3210 point 3; c) the Ser2net 'Removing [%s] from queue' line prints a queued non-bridge command. Decision wanted: does decision 8 cover a) and c)? No code change made. Not built.

2026-12-03 23:1x otgw-poc-dev. Architect verdict (relayed by the coordinator 23:03; he did not open the file:line himself, I re-opened them now at origin/dev 338b286e6+): (a) the derived PR=<letter> read-back and (c) the 'Ser2net: Removing [%s] from queue' print are acceptable under ADR-302 decision 8, which covers bridge TEXT only; both are already collected fields (field-list rows EV_PIC_CMD and Debug text). (b) the PIC answer line stays with TASK-3210 point 3. Facts re-read: triggerReadoutForSettingsCmd (OTGW-Core.ino ~3983) only compares a two-letter local copy and calls triggerPICsettingsReadout(); queryNextPICsetting builds snprintf_P 'PR=%c' with a fixed letter (~1345) and queues it; handlePICSerial prints cmdqueue[qi].cmd, the queued command, in the Removing line (~6993). CORRECTION to the architect's wording: a bridge settings command starts a full PR= read-back cycle (up to 15 letters), not one PR=x. Evidence: tests/test_bridge_line_never_queued_3194.py 6 tests green on real OTGW-Core.ino; 5 mutants red: queue sWrite in the bridge handler (2 tests), trigger forwards buf, cycle queues sWrite, Removing line prints sWrite. Docs: field-list EV_PIC_CMD row gets the derived-read-back note; the stale paragraph 'a bridge command that is passed on to the PIC reaches EV_PIC_CMD' is corrected (it was wrong since decision 8). AC1 ticked: there was no leak of bridge text to reproduce on old code, so no red-then-green run exists; the guard plus mutants is the evidence, stated as such. AC2: architect verdict above. AC3 (bench decode on a Classic and an OT-Direct unit) remains with the bench-tester after the next firmware build; no firmware change in this task.

2026-12-03 23:3x otgw-poc-dev: stays In Progress by coordinator order. AC#3 (bench decode on a Classic AND an OT-Direct unit: a command typed on port 25238, for example GW=1 or SB=, leaves no bridge text in the recording; only the derived PR=<letter> cycle and its answers appear) is handed to otgw-bench-tester on the next firmware build that contains a bridge command path. Architect note to match: a bridge settings command starts a full PR= read-back cycle (up to 15 letters), not a single PR=x.

2026-12-07 10:1x (otgw-dev), AC3 reading (coordinator OK 10:08): the .63 Classic decode (see TASK-3210 notes of the same time) shows a command sent over port 25238 is not in the remote telemetry stream (EV_PIC_CMD 0, answer line present). AC3 asks for a Classic unit AND an OT-Direct unit: the OT-Direct leg is open (.76 has no recorder ring; a PSRAM OT-Direct unit is needed). 'after the flip build only': question to otgw-architect, via the coordinator, what it means for the .63 recording (taken with the 574+831b2ae image, telemetry stream on).

2026-12-07 10:2x (otgw-dev), architect reading relayed by the coordinator 10:13 (task-3194 lines 21/28/34-38, ADR-217:96/98, ADR-302:145): 'after the flip build only' = a build that contains daaaf3c0f (574 qualifies); SAT off on a Classic is the right case; BUT AC3 asks for a typed command on port 25238 such as GW=1 or SB= during the recording (expected: no bridge text in the stream, only the derived PR= read cycle and the answers). The bench-tester typed PR=A (itself a report command), which does not count as the intended command. So AC3 stays OPEN: a GW=/SB= run on .63 after the 1 h soak (coordinator schedules it, about 11:08) plus the OT-Direct half on a unit WITH PSRAM (field tester; .76 has no recorder ring).

2026-12-07 11:3x (otgw-dev), CLASSIC HALF PROVEN on .63 (574+46af8c8, SAT enabled not controlling), as relayed by the coordinator 11:23 from the bench-tester and poc-dev's decode (I did not open the decode myself; ask otgw-poc-dev for his report): a typed GW=1 on port 25238 at 10:19:15.8Z and 10:19:40.9Z (laptop clock UTC), both answered 'GW: 1' by the PIC; remote telemetry window 10:19:00Z-10:20:30Z decoded: 189 events and 439 debug lines: the bridge text 'GW=1' appears 0 times in the events and 0 times in the debug lines; the answer line 'GW: 1' 2 times; the derived PR= read cycle 16 commands + 16 answers; 45 of 45 debug records decode without error. This is the intended command of the architect's reading (GW=/SB=, not PR=A). AC3 text: 'Bench check by otgw-bench-tester on a Classic unit and an OT-Direct unit: a command sent over port 25238 does not appear in the remote telemetry stream; after the flip build only'. The OT-Direct half is NOT done: .76 has no PSRAM, so no recorder ring and no remote telemetry recorder (bench-tester 08:20); an OT-Direct unit WITH PSRAM is needed. The AC text names both units and cannot be split as written: I do NOT tick; question for Robert in the morning list (accept the Classic half as done and split the OT-Direct half into its own task, or wait for a PSRAM OT-Direct unit).

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (d26a9c5c9), first in beta.535; AC1 ticked. Open AC2 (architect confirms ADR-302 decision 8 coverage) and AC3 (bench on a Classic and an OT-Direct unit: a port 25238 command does not appear in the telemetry stream) are bench-tester and architect evidence.

2026-12-24: the OT-Direct half of AC3 lapses. Robert, interactive in the otgw-docs session, answer read 02:18 on 2026-12-24: "Ja, die helft vervalt (Recommended)". The risk he accepted: on an OTGW32 with PSRAM this is only shown by host tests. An OTGW32 without PSRAM has no remote telemetry. Old text of AC3: Bench check by otgw-bench-tester on a Classic unit and an OT-Direct unit: a command sent over port 25238 does not appear in the remote telemetry stream; after the flip build only

2026-12-24 otgw-architect, answer to AC2, read in the source at dev 52bbcdcb4.
1. Queued commands: no. ADR-302 decision 8 keeps the text of a bridge command (port 25238) out of the recording. A queued command never holds that text. On a Classic the bridge bytes go only to enqueuePICTx(), not to the queue (OTGW-Core.ino:7095, :7108, :7140; tests/test_bridge_line_never_queued_3194.py, 6 of 6 green today). On OT-Direct the bridge line is muted and carries an origin flag (ADR-312, ADR-367). The PR= read-back that a bridge settings command starts, and the 'Removing ... from queue' line, hold our own text and may be recorded.
2. The raw PIC line in checkCommandResponse() (now OTGW-Core.ino:4374-4380): not a breach. It is an answer of the PIC, not bridge input, and ADR-326 accepts answers in the recording. In practice the line is not printed: the only caller, processOTnonFrameLine() (:6824-6830), calls the function only when the third character is a colon, and the line is for the other case.
No code change is needed.

2026-12-24 otgw-dev: no stored copy found of the decode of 2026-12-07, window 10:19:00Z to 10:20:30Z (looked at the unit's folder in remote-telemetry, bench-63 and the names in _comms; not a search of the whole disk). The counts in the note of 2026-12-07 were relayed; I never opened the decode. What is stored: the two sent commands and their answers (bench-63/2026-12-07_3259_574_46af8c8/gw1_25238.txt) and the firmware of that build with SHA256SUMS (_builds/rel_574_46af8c8). The server keeps recordings for 30 days, so that window should be there until about 2027-01-06. First step: download and decode it again and store it. Only when that fails: repeat the run on the Classic.

2026-12-24 otgw-dev: AC3 read from stored data. dashboard-builder downloaded the window 2026-12-07 10:19:00Z to 10:20:30Z of .63 again, after Robert's yes (interactive, 10:23: 'Ja, door dashboard-builder (Recommended)', relayed by the coordinator). GW=1, typed twice on port 25238 by the bench-tester, appears 0 times in 173 events and 0 times in 495 debug lines. The answer GW: 1 appears 2 times in each. The PR= read-back that follows has 16 commands and 16 answers. No decode errors, no gaps. The note of 2026-12-07 counted 189 events and 439 debug lines; that decode was not stored, so the difference stays unexplained. Ledger: 2.0.0-beta.574+46af8c8, last line.

2026-12-24 11:15 otgw-bench-tester: AC3 is met. Checked in decoded/events.log of the new download: "GW=1" 0 times, the answer "GW: 1" as a response 2 times (10:19:15.217Z and 10:19:40.271Z). otgw-docs counted the same files: "GW=" 0 times in the 173 events and 0 times in the 495 debug lines. The unit ran 2.0.0-beta.574+46af8c8.

2026-12-24: AC1 has a new text. Robert, interactive in the coordinator session, 13:50 on 2026-12-24: "Ja, tekst aanpassen (Recommended)". Old text of AC1: A host test with a bridge-origin command through the enqueue path is red on the old code and green on the fix: no EV_PIC_CMD event and no recorded debug line carry the command text
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A line that comes in over the bridge port 25238 is never put in the command queue, so its text cannot reach the PIC command event or a recorded debug line. A test now guards this. No firmware change was needed.

AC1: tests/test_bridge_line_never_queued_3194.py, 6 of 6 green on eab86695c (RC2, 12:09). Run again on 2026-12-24: a copy of the source that puts the bridge line in the queue fails 2 of the 6 tests, the real code passes all 6 (OTGW-field-data/_comms/evidence-20261224/3194_red_green.log). The test reads the source text; it does not run the code. The text of AC1 follows Robert's answer of 13:50 on 2026-12-24: "Ja, tekst aanpassen (Recommended)".
AC2: answer of otgw-architect, 2026-12-24, at 52bbcdcb4.
AC3: recording of 2026-12-07 of a unit with 2.0.0-beta.574+46af8c8: "GW=" 0 times in 173 events and 495 debug lines, the answer "GW: 1" twice.

Risk that stays: on an OTGW32 with extra memory this is shown by host tests only (test_otd_ring_bridge_flag_3135.py). Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->

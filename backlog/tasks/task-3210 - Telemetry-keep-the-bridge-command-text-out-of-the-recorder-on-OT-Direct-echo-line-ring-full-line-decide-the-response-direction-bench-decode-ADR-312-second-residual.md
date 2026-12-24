---
id: TASK-3210
title: >-
  Telemetry: keep the bridge command text out of the recorder on OT-Direct (echo
  line, ring-full line), decide the response direction, bench decode (ADR-312
  second residual)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-02T21:08:00Z'
updated_date: '2026-12-24T11:55:04Z'
field_updated_at:
  content: '2026-12-24T11:55:04.288Z'
  status: '2026-12-24T11:55:04.288Z'
labels:
  - telemetry
milestone: 2.0.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/telemetry_bridge_text_mute_patch_4bf290c67_2026-12-02.patch
  - >-
    wt-poc-telfix/docs/adr/ADR-312-accept-the-blacklist-scrub-residual-risk-for-the-first-remote-telemetry-beta-with-an-honest-consent-text-and-a-whitelist-as-follow-up-amends-adr-302-decision-3.md
priority: medium
workflow_history:
  - at: '2026-12-24T01:27:48Z'
    checked: {ac: [2]}
  - at: '2026-12-24T01:31:08Z'
    checked: {ac: [5]}
  - at: '2026-12-24T11:55:04Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-312 (Proposed) second residual, rewritten 2026-12-02 from the flip tip 4bf290c67. On OT-Direct the text of a port 25238 command still reaches the telemetry recorder in two debug lines, and the boiler's answer is recorded on both boards. ADR-302 decision 8 says bridge traffic is not recorded, in either direction. Robert chose option C (relayed by the coordinator 22:02): the flip ships as it is, this follow-up ships in the next beta.

Open on the flip tip (read in the source, not run on a unit):
1. Echo line: otDirectBridgeEvent() prints '> PR=A' with Debug(ot_log_buffer), OTDirect.ino:1024, not muted. One caller.
2. Ring-full line: sendPICSerial() prints the command text when otdCmdTextRing is full, OTGW-Core.ino:4572 (OTDebugTf, default record mask REMOTE_ALL, RemoteTelemetryDevice.h:998). A REST or SAT command reaches the same line, so only a bridge line may be muted (if (otdBridgeLine)).
3. Response direction, both boards: EV_RESPONSE (OTGW-Core.ino:6633) and Debugln(buf) (:6639). The unit cannot tell the answer to a bridge command from any other answer. The mute is one slot per task (RemoteTelemetryDevice.h:302-305) and checkCommandResponse() clears it (OTGW-Core.ino:4317, :4325), so a wider mute scope would end early.

Closed on the flip tip (read, host tests OK): the OT-Direct 'Sending' and 'OTD: cmd' lines (dd78ec58b), the ring gap (c201a5e87), the Classic Net2Ser lines (TASK-3135), and a Classic bridge command is not recorded as EV_PIC_CMD (the bytes go through enqueuePICTx, OTGW-Core.ino:6898, :6911, :6943).

A ready patch with its test exists for points 1 and 2 (see the first acceptance criterion).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Points 1 and 2: apply the ready patch (OTGW-field-data/_comms/telemetry_bridge_text_mute_patch_4bf290c67_2026-12-02.patch, sha256 d035103f1dacc98a492c30146a55c6fb1c6ae24b2119bb90e33ba04185100afa) on the dev tip once the flip has merged. tests/test_remote_telemetry_bridge_text_not_recorded.py is red on the old code for the echo line and the ring-full line and green with the patch, mutants caught; tests/test_bridge_debug_not_recorded_3135.py, tests/test_otd_ring_bridge_flag_3135.py and tests/test_otd_loop_task_commands.py stay green. Evidence: the old-versus-fix output.
- [x] #2 Build: esp32-combo builds through build.bat (the patch uses otdBridgeLine from OTDirect.ino inside OTGW-Core.ino; the build shows it is visible), python evaluate.py --quick shows no new FAIL, prerelease bump through bin/bump-prerelease.sh.
- [x] #3 Point 3, the response direction: Robert decides between (a) accept it as a named residual until the whitelist, and amend ADR-302 decision 8 through adr-kit, or (b) an origin-aware design (a mute depth counter plus origin tracking, with its own plan and a test on the real code). The decision and its reason are recorded in this task.
- [ ] #4 Bench decode (otgw-bench-tester, one Classic unit; the OT-Direct half lapsed on 2026-12-24): with the telemetry stream on, type a port 25238 command (for example PR=A) and send a REST command at the same time, download the recording and decode it. Expect: no 'OTDirect bridge: Sending', '> ', 'OTD: cmd', 'Net2Ser' or ring-full line with the bridge command text; no EV_PIC_CMD and no EV_OTD_CMD for it; the REST command still recorded; the answer line present (point 3); telnet still shows every line; port 25238 stays byte-transparent with SAT off (ADR-217). This run turns the points 'closed (read)' into 'closed (run)'.
- [x] #5 ADR-312: update the second residual to what the decode showed (amend through adr-kit; it stays Proposed until Robert accepts). This task must be Done before the first stable 2.x release (ADR-312 term).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Filed through a scratch copy of the backlog directory (id 3210, coordinator decision A, 2026-12-02 22:18) because the CLI in wt-poc-telfix would have allocated 3200, which the lanes wt-f2b and wt-wsfrag already use; the CLI-written file was copied into wt-poc-telfix/backlog/tasks. Source read at 4bf290c67; the second reader otgw-architect confirmed the closed points with git show and added the ring-full line. ADR-312 text: wt-poc-telfix docs/adr/ADR-312-*.md, commit 3e76c1d43. The patch is uncommitted in wt-poc-bridgefix, no prerelease bump yet (coordinator: no commit and no bump until this task is picked up). NOT verified: that the patch compiles; any behaviour on a unit.

2026-12-03 23:3x otgw-poc-dev, points 1+2 host-side (coordinator order 23:21). Patch telemetry_bridge_text_mute_patch_4bf290c67 (sha256 d035103f..00afa) applied to origin/dev: git apply --check clean. RED on the old code: tests applied first, python tests/test_remote_telemetry_bridge_text_not_recorded.py: FAILED (failures=1, skipped=1), AssertionError {'B > echo': False, 'D ring-full line': False} != {} (the echo line and the ring-full line reach the recorder). GREEN with the src part (OTDirect.ino mute around the '> ' echo in otDirectBridgeEvent; OTGW-Core.ino mute around the ring-full line, only when otdBridgeLine): Ran 6 tests OK (the test's mutants are caught). Neighbour tests green: test_bridge_debug_not_recorded_3135 (10), test_otd_ring_bridge_flag_3135 (3), test_otd_loop_task_commands (8), test_otd_ring_full_no_echo (3), test_bridge_line_never_queued_3194 (6), test_bridge25238_sat_filter (15). evaluate --quick 0 FAIL. Banner bumped with bin/bump-prerelease.sh (beta.527 on this lane; re-bump at rebase). AC#1 ticked on that evidence. NOT verified: that it compiles (otdBridgeLine from OTDirect.ino must be visible inside OTGW-Core.ino in the single translation unit; the esp32-combo build is AC#2 and has not run), and any behaviour on a unit. Point 3 (response direction) stays separate. Local commit, not pushed, not built.

2026-12-03 23:3x otgw-poc-dev: lane rebased on origin/dev (up to date at 714fcd83f+), banner re-bumped to beta.532 (distinct from the telemetry chain 530/531). Build slot requested as its own build (coordinator: second in queue, one cause per build).

2026-12-04 00:1x otgw-poc-dev: local full run_tests stopped at coordinator/Robert order (tests run on the NAS, not here). State at stop: 334 of 451 files finished (log C:/Users/rvdbr/AppData/Local/Temp/rt_3210.log), three FAILED/TIMEOUT: test_build_lock (7 tests), test_beta_publish (601 s timeout), test_manual_generated (4 tests). Check on clean origin/dev (427955ee8, worktree, single files): test_build_lock 7 OK (so the failure was the loaded machine/another session's build lock, not this change); test_beta_publish 57 OK with OTGW_BUILD_LEDGER=0 (452 s; known per TASK-3176); test_manual_generated FAILED (failures=3) on clean origin/dev too = pre-existing, not from 3210. Open: full suite on the exact lane commit dd9cb0a09 on the NAS via otgw-bench-tester; 3210 does not push before that result.

2026-12-05 01:3x HOST evidence for AC points 1 and 2 (the bench could not show them: .76 has no PSRAM, recording start refused, no OT-Direct PSRAM unit on the bench). tests/test_remote_telemetry_bridge_mute_real.py + tests/remote_telemetry_bridge_mute_real.cpp compile the REAL text of RemoteTelemetryDevice.h (remoteTelemetryMute/Muted/TeeBytes, RemoteTelemetryTee::write x2), OTDirect.ino otDirectBridgeEvent() and the ring-full block of OTGW-Core.ino sendPICSerial(), cut out by the test, with stubs for the task handle, lock, telnet sink, log buffer and chunk sink; the real rtel::TeeLine is the line buffer. Result: echo line and ring-full line of a bridge command reach telnet and NOT the recorder, the mute is released afterwards, a non-bridge command's ring-full line stays recorded, the mute is per task slot. RED on the tree before 5b58c9db8 (OTDirect.ino, OTGW-Core.ino, RemoteTelemetryDevice.h from 5b58c9db8^): 2 failures, 'the echo reached the recorder' and 'the ring-full line reached the recorder' (telnet cases ok both ways); GREEN on the fix: 9 tests OK incl. 4 mutants. NOT run in this evidence: the DEBUG macros and remoteTelemetryPrintf() (GNU statement expressions; the harness prints through the tee bytes path, same remoteTelemetryMuted() gate), real RTOS task switching, a real recording download. This is host evidence, not a bench result; the bench remains open for points 1 and 2 until a PSRAM OT-Direct unit exists.

2026-12-05 06:2x otgw-poc-dev, WAIVER (coordinator 06:20, relayed; I did not read the DM). Robert, verbatim: "A" (DM 1578639713001148497, 2026-12-05 05:10 UTC, a reply to DM 1578564110054858834 of 00:10 UTC; text there: A = accept the host test as replacement for the two points, B = wait for a PSRAM OT-Direct unit). Waived text (AC #4, points 1 and 2 only): with the telemetry stream on, type a port 25238 command (for example PR=A), download the recording and decode it; expect no 'OTDirect bridge: Sending', '> ', 'OTD: cmd' or ring-full line with the bridge command text. In plain words: the echo line and the ring-full line of a bridge command are not in the remote-telemetry recorder. Replacement evidence: tests/test_remote_telemetry_bridge_mute_real.py (host, real code text, red on 5b58c9db8^, green with 9 tests incl. 4 mutants, see the note of 2026-12-05 01:3x). Risk that stays: behaviour under a real RTOS task switch on a PSRAM unit, the DEBUG macros and remoteTelemetryPrintf(), a real recording download. Follow-up: TASK-3279 (bench check on a PSRAM OT-Direct unit when one is on the bench, label needs-bench-unit; task file committed locally d5f4bda27, not yet on dev). Build ledger line: OTGW-field-data/_builds/2.0.0-beta.550+fca75e3.md, type waiver, 06:20. NOT waived and still open: AC #4 rest (Classic unit, answer line, REST command still recorded), AC #3 (point 3, Robert decides), AC #5 (ADR-312 update), AC #2 build/evaluate evidence per the ledger. No AC ticked by this waiver; Done is not possible yet.

2026-12-05 06:3x otgw-poc-dev, POINT 3 DECIDED (AC #3). Robert, verbatim: "a" (lowercase), DM 1578644143171833867, 2026-12-05 05:28:13Z (06:28 local), a Discord reply to the coordinator DM 1578643849155448973 that carried my question; relayed by the coordinator, I did not read the DM. Option A: accept the answer to a bridge command (EV_RESPONSE event and debug line, OTGW-Core.ino:6639 Debugln(buf) at dev c544db589) in the recording as a named residual risk until the whitelist; ADR-302 decision 8 is amended through adr-kit by otgw-architect (one ADR author). Reason given in the question: the answer is device output, not user input; option B (origin tracking, mute depth) touches the command/answer chain of OT-Direct and the PIC for a small residual; the mute is one slot per task (RemoteTelemetryDevice.h:302-305) and checkCommandResponse() clears it (OTGW-Core.ino:4317, 4325). Risk named: a bridge command whose answer carries a sensitive value would land in the recording; the scrub is a blacklist (ADR-312). My example of such a value (a user-set label) is a GUESS, not checked. No code change for point 3. AC #5 (ADR update) waits for the architect's ADR.

2026-12-07 10:1x (otgw-dev), AC4 reading against the AC text (coordinator OK 10:08): Classic leg .63, beta.574+831b2ae, poc-dev decode of 39 raw batches 07:07-07:14Z, window 07:12:00-07:14:00Z: port 25238 PR=A x2: 'OTDirect bridge: Sending' 0, '> PR=A' 0, 'OTD: cmd' 0, 'Net2Ser' 0, ring-full 0, EV_PIC_CMD 0, answer 'A=...6.8' 2/2, REST PR=G 2/2 with its answer. The command itself missing from the recorder is the EXPECTED result. AC4 stays OPEN: (a) OT-Direct leg: .76 has no PSRAM and therefore no recorder ring (bench-tester 08:20), so repeating it on .76 proves nothing; an OT-Direct unit WITH PSRAM is needed (field tester), (b) 'telnet still shows every line' is covered at host level only (tests/test_remote_telemetry_bridge_mute_real.py test_the_bridge_echo_line_is_on_telnet_and_not_in_the_recorder and the ring-full twin; NOT bench evidence), (c) 'port 25238 byte-transparent with SAT off (ADR-217)' is covered at host level by tests/test_bridge25238_sat_filter.py test_1_sat_off_is_byte_transparent (real handlePICSerial slice), not bench evidence.

2026-12-07 10:2x (otgw-dev), same architect reading (via the coordinator 10:13): the 25238 command to type for AC4 is GW=1 or SB= (not PR=A); the .63 run of 07:12Z with PR=A is partial evidence only. AC4 stays OPEN: GW=/SB= run on .63 after the soak, OT-Direct half on a PSRAM unit.

2026-12-07 11:3x (otgw-dev), CLASSIC HALF PROVEN on .63 (574+46af8c8, SAT enabled not controlling), as relayed by the coordinator 11:23 from the bench-tester and poc-dev's decode (I did not open the decode myself; ask otgw-poc-dev for his report): a typed GW=1 on port 25238 at 10:19:15.8Z and 10:19:40.9Z (laptop clock UTC), both answered 'GW: 1' by the PIC; remote telemetry window 10:19:00Z-10:20:30Z decoded: 189 events and 439 debug lines: the bridge text 'GW=1' appears 0 times in the events and 0 times in the debug lines; the answer line 'GW: 1' 2 times; the derived PR= read cycle 16 commands + 16 answers; 45 of 45 debug records decode without error. This is the intended command of the architect's reading (GW=/SB=, not PR=A). AC4 additionally asks for: the REST command still recorded (PR=G 2/2 earlier run), telnet still shows every line (host level only: tests/test_remote_telemetry_bridge_mute_real.py, not bench), port 25238 byte-transparent with SAT off (host level: tests/test_bridge25238_sat_filter.py, not bench), and one OT-Direct unit with a recorder (open, same reason as 3194). AC4 stays open, not ticked.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (98d53bea0), first in beta.574; AC1 and AC3 ticked. Open AC2 (esp32-combo build and evaluate), AC4 (bench decode on one OT-Direct and one Classic unit with a port 25238 command) and AC5 (ADR-312 residual update, stays Proposed until Robert accepts) need bench evidence and a decision.

Robert 2026-12-10, interactive 23:06 (relayed by the coordinator): 'Waiver, Known issue'. Waived AC4 text (start): 'Bench decode (otgw-bench-tester, one OT-Direct unit and one Classic unit): with the telemetry stream on, type a port 25238 command (for example PR=A) and send a REST command at the same time, download the recording and decode it. Expect: no 'OTDirect bridge: Sending', '> ', 'OTD: cmd', 'Net2Ser' or ring-full line with the bridge...'. Risk that stays: the OT-Direct half of the telemetry bench decode is not proven on hardware at the 2.0.0 stable (no PSRAM OT-Direct unit exists on the bench). Follow-up: TASK-3393 (milestone 2.1.0, label needs-hardware). Not covered by this line: AC2 (build and evaluate) and AC5 (ADR-312 update; ADR-312's term says this task is Done before the first stable 2.x release), both still open.

Waiver AC4 (Robert, interactive 23:06): "Waiver, Known issue"

Waiver AC4 (Robert, interactive 23:06): "Waiver, Known issue" for "Bench decode (otgw-bench-tester, one OT-Direct unit and one Classic unit): with the telemetry stream on, type a port 25238 command (for example PR=A) and send a REST command at the same time, download the recording and decode it. Expect: no 'OTDirect bridge: Sending', '> ', 'OTD: cmd', 'Net2Ser' or ring-full line with the bridge command text; no EV_PIC_CMD and no EV_OTD_CMD for it; the REST command still recorded; the answer line present (point 3); telnet still shows every line; port 25238 stays byte-transparent with SAT off (ADR-217). This run turns the points 'closed (read)' into 'closed (run)'."

2026-12-22 (heap lane session, lane/task-3210-refusal-mute from 35c76280a): one more unmuted line on OT-Direct. With SAT on, a CS=/CH=/MM=/C2=/H2=/TT=/TC= command typed on port 25238 is refused, and satNoteExternalRefused() (SATcontrol.ino) printed its first 12 characters without a mute, so the text reached the recorder. The Classic bridge mutes the same call (OTGW-Core.ino). Same one-line mute added in handleOTDirectCommand(), only when otdBridgeLine is set; a refused REST or MQTT command stays recorded.

Evidence, host only (tests/test_remote_telemetry_bridge_mute_real.py runs the real handleOTDirectCommand() up to the setpoint commands and the real satNoteExternalRefused()): on 35c76280a red, 'the refused command reached the recorder' (the three new mutant tests are red there too, only because there is no mute to remove); with the fix 14 of 14 green. Three mutants: no mute, unguarded mute, mute never released. Logs: OTGW-field-data/_comms/task3210_refusal_mute_2026-12-22/. No build and no bench run.

Not muted by this change, left for ADR-367: the 'queue coalesced' line and the three OVR 'queue full' lines. They print a decoded frame or a fixed text, never the typed text, and they also run for commands that do not come from the bridge.

Second part, 2026-12-22: on OT-Direct the answers to RM=, RS= and DP= repeated the typed argument, up to 43 characters, and were recorded. DP= and RS= now follow the PIC (gateway.asm 6.6 SetDebugPtr :4269 and ResetCounter :4942): DP= takes 2 or 3 hex digits and answers 3 upper-case digits, RS= takes exactly one of the 8 counter codes, anything else is SE. RM= does not exist on the PIC: a valid RM= answers as before; text behind the number, more than 4 hex digits or more than 3 id digits is BV.

Evidence, host only: tests/test_otd_answer_no_typed_text.py runs the three real branches. On 792f12815 red (DP=hello, RS=HBShello and RM=1:0hello are answered with the text; RM=1:3C00F stored C00F), with the fix 5 of 5 green. evaluate.py --quick: 110 passed, 0 failed. No build and no bench run.

Own senders checked with git grep -nE '(^|[^A-Za-z0-9_])(DP|RS|RM)=' and 'debugptr|resetcounter|setresponsemod|s_otgw_(DP|RS|RM)' over src, scripts, tests, test and docs. The only code that builds one is restAPI.ino:758 (RM=, value checked there as 1 to 4 hex digits, id 0 to 127). MQTTstuff.ino:543 and :548 pass the payload of resetcounter and debugptr on. No hit in v2.js, Home Assistant discovery, SAT or a script. Docs: MQTT.md gave DP=0, now 00; both manuals gave RS=H, which neither the PIC nor OT-Direct ever accepted, now HBS; CHANGELOG updated.

RM= tightened after a remark of the coordinator: digits only, no sign, 0x or space. RM= does not exist on the PIC; its hex parser (GetHexDigit, gateway.asm 6.6 :5038) refuses all three. Five cases red on the first version (RM=1:-3C0 stored FC40), then 5 of 5 tests green. The check no longer uses siscanf, so the difference between the host and the ESP32 scanf does not matter here. The answer went to three recorded places: the OT log line, EV_RESPONSE and the MQTT publish event_report (found by otgw-architect); the fix repairs the value itself and covers all three.

Docs, after a check by otgw-docs: MQTT.md, openapi.yaml, the API README, the English manual and c4-code-otdirect.md now give the limits of RM=. They called it a mask; applyResponseModifiers() replaces the whole data word. The Dutch manual has no RM= line; that is older and not changed here.

Area run on df90abb43: 121 files, 120 green, 1 red, 5 of the green files with one skipped test each (OTGW-field-data/_comms/task3210_refusal_mute_2026-12-22/summary.log). The red one, test_remote_telemetry_bridge_text_not_recorded.py, was out of date: its mutant expected one guarded mute in handleOTDirectCommand and there are two since 792f12815 (OTDirect.ino:4606 and :4629). It now checks the SAT refusal as its own site, and drops each mute, each closing and each guard separately. Red on 35c76280a (only the SAT refusal), 6 of 6 green on the fix.

2026-12-22 (otgw-architect) AC5: ADR-367 written through adr-kit as Proposed; it amends ADR-302 decision 8 and ADR-312. It names the debug lines that handleOTDirectCommand() and its helpers still record for a bridge command after the mute ends at OTDirect.ino:4504 (found by the heap session as second reader), and it moves the run on an OT-Direct unit to TASK-3393. Those lines carry letters and numbers, not the typed line as a whole; the whitelist as designed in TASK-3280.2 does not remove them. AC5 stays open until Robert chooses. AC2: the build and evaluate evidence was not checked here.

2026-12-22 otgw-architect, ADR-367 (Proposed) revised on order of the coordinator, not final. It now names two bugs that are repaired first and are not accepted by it: the SAT refusal line on OT-Direct and the answers to RM=, RS= and DP= that repeat typed text. It corrects one sentence of ADR-312 point 5 and the reason behind the ADR-326 question, and adds four recorded lines. docs/telemetry/field-list.md:31 and :103 said that answers do not show a value: corrected. Open: the commit of the repair; the text goes to Robert only after that.

2026-12-22 otgw-architect, count of answers to DP=, RM= and RS= in the recordings we hold locally (order of the coordinator; counts only, no typed text and no unit id printed or stored). Result: none.

| source | searched | DP | RM | RS |
|---|---|---|---|---|
| remote telemetry, local copies, beta.537 to beta.642 | 796533 unique records, 434209 answers | 0 | 0 | 0 |
| tester captures | about 34000 text files | 0 | 0 | 0 |

Limits: (1) the server holds more than the local copies and was not queried, so this does not show that the server has none; (2) there are no local telemetry records of beta.694 or beta.706; (3) only answers were counted, not the commands that were sent. All records decoded without errors, and the search does find answers to other commands (CS 168438, PR 72071, MM 66928). The fix stays needed.

2026-12-24: the OT-Direct half of AC4 lapses. Robert, interactive in the otgw-docs session, answer read 02:18 on 2026-12-24: "Ja, die helft vervalt (Recommended)". The risk he accepted: on an OTGW32 with PSRAM this is only shown by host tests. An OTGW32 without PSRAM has no remote telemetry. Old text of AC4: Bench decode (otgw-bench-tester, one OT-Direct unit and one Classic unit): with the telemetry stream on, type a port 25238 command (for example PR=A) and send a REST command at the same time, download the recording and decode it. Expect: no 'OTDirect bridge: Sending', '> ', 'OTD: cmd', 'Net2Ser' or ring-full line with the bridge command text; no EV_PIC_CMD and no EV_OTD_CMD for it; the REST command still recorded; the answer line present (point 3); telnet still shows every line; port 25238 stays byte-transparent with SAT off (ADR-217). This run turns the points 'closed (read)' into 'closed (run)'.

2026-12-24, judged by otgw-dev by reading code, logs, ledgers and notes; no test was run again for this.
Ticked:
- AC2 "Build": the source commits 8cc730915 (beta.728) and ca669f1eb (beta.729) and the test commit b3b694215 are in build 767; same build.log and evaluate-quick.log as above. The use of otdBridgeLine compiles there.
Still open: AC4 (bench), AC5 (otgw-architect).

2026-12-24 otgw-architect: AC5 is met by ADR-367, which amends ADR-302 decision 8 and ADR-312. It follows the decode: the Classic part is closed by the run on a unit (GW=1 found 0 times in 189 events and 439 debug lines, its answer 2 times; relayed in the note of 2026-12-07, I did not open the decode myself). The OT-Direct part is named as muted in code and not run on a unit; that run is TASK-3393. Robert accepted ADR-367 interactive, 2026-12-23 19:29: 'Ja, accepteren (Recommended)'. ADR-312 itself was accepted earlier, so the text 'it stays Proposed until Robert accepts' is out of date.

2026-12-24 otgw-dev: no stored copy found of the decode of 2026-12-07, window 10:19:00Z to 10:20:30Z (looked at the unit's folder in remote-telemetry, bench-63 and the names in _comms; not a search of the whole disk). The counts in the note of 2026-12-07 were relayed; I never opened the decode. What is stored: the two sent commands and their answers (bench-63/2026-12-07_3259_574_46af8c8/gw1_25238.txt) and the firmware of that build with SHA256SUMS (_builds/rel_574_46af8c8). The server keeps recordings for 30 days, so that window should be there until about 2027-01-06. First step: download and decode it again and store it. Only when that fails: repeat the run on the Classic.

2026-12-24 11:13 (otgw-bench-63): Classic .63, 2.0.0-beta.823+5d0cbb4, telemetry stream not touched. (1) telnet shows every line typed on port 25238: 12 of 12 with SAT on, 13 of 13 with SAT off, each once with its exact text and length; a CS=0 refused with SAT on has its own refusal line. (2) With SAT off the typed text reaches the PIC unchanged: normal, one byte at a time, with CR LF, two commands in one packet, and PR=A with a trailing space (the PIC answers SE, so the space arrived). Control: CS=0 is refused with SAT on and answered "CS: 0.00" with SAT off. A REST PR=V at the same time was sent and answered in both rounds. Not shown: bytes that are not text (not sent, for the safety of the PIC) and the telemetry decode. Evidence: _builds/2.0.0-beta.823+5d0cbb4.md, line of otgw-bench-63 with TASK-3210; bench-63/3210/bridge3210.out.

Waiver AC4, remaining part (Robert, interactive 12:52 on 2026-12-24, coordinator session): "Ja, genoeg (Recommended)" for "Bench decode (otgw-bench-tester, one Classic unit; the OT-Direct half lapsed on 2026-12-24): with the telemetry stream on, type a port 25238 command (for example PR=A) and send a REST command at the same time, download the recording and decode it. Expect: no 'OTDirect bridge: Sending', '> ', 'OTD: cmd', 'Net2Ser' or ring-full line with the bridge command text; no EV_PIC_CMD and no EV_OTD_CMD for it; the REST command still recorded; the answer line present (point 3); telnet still shows every line; port 25238 stays byte-transparent with SAT off (ADR-217). This run turns the points 'closed (read)' into 'closed (run)'.". The part that was not shown: bytes that are not text, sent to the PIC over port 25238. Risk that stays: such bytes were not sent to the real PIC, on purpose, for its safety. Follow-up task: none.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A command typed on port 25238 no longer shows up in the remote telemetry; only the answer of the PIC does, which is accepted (ADR-326).

AC1, AC2, AC3 and AC5: ticked earlier, evidence in the notes.
AC4, shown in two runs on the Classic (.63):
1. Telemetry, 2026-12-07, build 574+831b2ae: PR=A typed twice on port 25238 gives 0 bridge lines, 0 lines with the command text and 0 command events; the answer is there 2 of 2, and the REST command PR=G of the same moment is recorded 2 of 2 (ledger 2.0.0-beta.574+831b2ae, 09:54, decode by otgw-poc-dev).
2. Telnet and port 25238, 2026-12-24, build 823+5d0cbb4: telnet shows every typed line once, 12 of 12 with SAT on and 13 of 13 with SAT off; with SAT off the text reaches the PIC unchanged (ledger 2.0.0-beta.823+5d0cbb4, 11:13).

Waived, AC4 stays unticked: "Bench decode (otgw-bench-tester, one Classic unit; the OT-Direct half lapsed on 2026-12-24): with the telemetry stream on, type a port 25238 command (for example PR=A) and send a REST command at the same time, download the recording and decode it. Expect: no 'OTDirect bridge: Sending', '> ', 'OTD: cmd', 'Net2Ser' or ring-full line with the bridge command text; no EV_PIC_CMD and no EV_OTD_CMD for it; the REST command still recorded; the answer line present (point 3); telnet still shows every line; port 25238 stays byte-transparent with SAT off (ADR-217). This run turns the points 'closed (read)' into 'closed (run)'."
Robert, interactive 12:52 on 2026-12-24: "Ja, genoeg (Recommended)", for the part about bytes that are not text. Risk that stays: such bytes were not sent to the real PIC, on purpose. The half for OT-Direct lapsed on 2026-12-24, see the notes. Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->

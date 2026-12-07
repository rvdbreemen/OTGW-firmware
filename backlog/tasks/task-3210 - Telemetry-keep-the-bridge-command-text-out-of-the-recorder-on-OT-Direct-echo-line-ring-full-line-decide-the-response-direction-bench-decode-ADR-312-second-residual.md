---
id: TASK-3210
title: >-
  Telemetry: keep the bridge command text out of the recorder on OT-Direct (echo
  line, ring-full line), decide the response direction, bench decode (ADR-312
  second residual)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-02T21:08:00Z'
updated_date: '2026-12-07T09:17:44Z'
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
- [ ] #2 Build: esp32-combo builds through build.bat (the patch uses otdBridgeLine from OTDirect.ino inside OTGW-Core.ino; the build shows it is visible), python evaluate.py --quick shows no new FAIL, prerelease bump through bin/bump-prerelease.sh.
- [x] #3 Point 3, the response direction: Robert decides between (a) accept it as a named residual until the whitelist, and amend ADR-302 decision 8 through adr-kit, or (b) an origin-aware design (a mute depth counter plus origin tracking, with its own plan and a test on the real code). The decision and its reason are recorded in this task.
- [ ] #4 Bench decode (otgw-bench-tester, one OT-Direct unit and one Classic unit): with the telemetry stream on, type a port 25238 command (for example PR=A) and send a REST command at the same time, download the recording and decode it. Expect: no 'OTDirect bridge: Sending', '> ', 'OTD: cmd', 'Net2Ser' or ring-full line with the bridge command text; no EV_PIC_CMD and no EV_OTD_CMD for it; the REST command still recorded; the answer line present (point 3); telnet still shows every line; port 25238 stays byte-transparent with SAT off (ADR-217). This run turns the points 'closed (read)' into 'closed (run)'.
- [ ] #5 ADR-312: update the second residual to what the decode showed (amend through adr-kit; it stays Proposed until Robert accepts). This task must be Done before the first stable 2.x release (ADR-312 term).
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
<!-- SECTION:NOTES:END -->

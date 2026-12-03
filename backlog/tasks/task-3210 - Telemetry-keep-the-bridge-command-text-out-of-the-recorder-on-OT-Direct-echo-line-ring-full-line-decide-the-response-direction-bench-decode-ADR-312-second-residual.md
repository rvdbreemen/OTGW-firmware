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
updated_date: '2026-12-03 23:13'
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
- [ ] #3 Point 3, the response direction: Robert decides between (a) accept it as a named residual until the whitelist, and amend ADR-302 decision 8 through adr-kit, or (b) an origin-aware design (a mute depth counter plus origin tracking, with its own plan and a test on the real code). The decision and its reason are recorded in this task.
- [ ] #4 Bench decode (otgw-bench-tester, one OT-Direct unit and one Classic unit): with the telemetry stream on, type a port 25238 command (for example PR=A) and send a REST command at the same time, download the recording and decode it. Expect: no 'OTDirect bridge: Sending', '> ', 'OTD: cmd', 'Net2Ser' or ring-full line with the bridge command text; no EV_PIC_CMD and no EV_OTD_CMD for it; the REST command still recorded; the answer line present (point 3); telnet still shows every line; port 25238 stays byte-transparent with SAT off (ADR-217). This run turns the points 'closed (read)' into 'closed (run)'.
- [ ] #5 ADR-312: update the second residual to what the decode showed (amend through adr-kit; it stays Proposed until Robert accepts). This task must be Done before the first stable 2.x release (ADR-312 term).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Filed through a scratch copy of the backlog directory (id 3210, coordinator decision A, 2026-12-02 22:18) because the CLI in wt-poc-telfix would have allocated 3200, which the lanes wt-f2b and wt-wsfrag already use; the CLI-written file was copied into wt-poc-telfix/backlog/tasks. Source read at 4bf290c67; the second reader otgw-architect confirmed the closed points with git show and added the ring-full line. ADR-312 text: wt-poc-telfix docs/adr/ADR-312-*.md, commit 3e76c1d43. The patch is uncommitted in wt-poc-bridgefix, no prerelease bump yet (coordinator: no commit and no bump until this task is picked up). NOT verified: that the patch compiles; any behaviour on a unit.

2026-12-03 23:3x otgw-poc-dev, points 1+2 host-side (coordinator order 23:21). Patch telemetry_bridge_text_mute_patch_4bf290c67 (sha256 d035103f..00afa) applied to origin/dev: git apply --check clean. RED on the old code: tests applied first, python tests/test_remote_telemetry_bridge_text_not_recorded.py: FAILED (failures=1, skipped=1), AssertionError {'B > echo': False, 'D ring-full line': False} != {} (the echo line and the ring-full line reach the recorder). GREEN with the src part (OTDirect.ino mute around the '> ' echo in otDirectBridgeEvent; OTGW-Core.ino mute around the ring-full line, only when otdBridgeLine): Ran 6 tests OK (the test's mutants are caught). Neighbour tests green: test_bridge_debug_not_recorded_3135 (10), test_otd_ring_bridge_flag_3135 (3), test_otd_loop_task_commands (8), test_otd_ring_full_no_echo (3), test_bridge_line_never_queued_3194 (6), test_bridge25238_sat_filter (15). evaluate --quick 0 FAIL. Banner bumped with bin/bump-prerelease.sh (beta.527 on this lane; re-bump at rebase). AC#1 ticked on that evidence. NOT verified: that it compiles (otdBridgeLine from OTDirect.ino must be visible inside OTGW-Core.ino in the single translation unit; the esp32-combo build is AC#2 and has not run), and any behaviour on a unit. Point 3 (response direction) stays separate. Local commit, not pushed, not built.

2026-12-03 23:3x otgw-poc-dev: lane rebased on origin/dev (up to date at 714fcd83f+), banner re-bumped to beta.532 (distinct from the telemetry chain 530/531). Build slot requested as its own build (coordinator: second in queue, one cause per build).

2026-12-04 00:1x otgw-poc-dev: local full run_tests stopped at coordinator/Robert order (tests run on the NAS, not here). State at stop: 334 of 451 files finished (log C:/Users/rvdbr/AppData/Local/Temp/rt_3210.log), three FAILED/TIMEOUT: test_build_lock (7 tests), test_beta_publish (601 s timeout), test_manual_generated (4 tests). Check on clean origin/dev (427955ee8, worktree, single files): test_build_lock 7 OK (so the failure was the loaded machine/another session's build lock, not this change); test_beta_publish 57 OK with OTGW_BUILD_LEDGER=0 (452 s; known per TASK-3176); test_manual_generated FAILED (failures=3) on clean origin/dev too = pre-existing, not from 3210. Open: full suite on the exact lane commit dd9cb0a09 on the NAS via otgw-bench-tester; 3210 does not push before that result.
<!-- SECTION:NOTES:END -->

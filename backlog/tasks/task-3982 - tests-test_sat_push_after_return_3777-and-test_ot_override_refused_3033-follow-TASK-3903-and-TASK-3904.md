---
id: TASK-3982
title: >-
  tests: test_sat_push_after_return_3777 and test_ot_override_refused_3033
  follow TASK-3903 and TASK-3904
status: Done
assignee:
  - '@claude'
created_date: '2026-12-30T19:57:00Z'
updated_date: '2027-01-01T00:14:00Z'
labels:
  - tests
  - sat
milestone: 2.0.3
dependencies: []
priority: low
field_updated_at:
  status: '2026-12-30T23:17:41.821Z'
  assignee: '2026-12-30T22:43:02.846Z'
  content: '2026-12-31T15:31:06.940Z'
workflow_history:
  - at: '2026-12-30T22:43:02Z'
    from: To Do
    status: In Progress
  - at: '2026-12-30T23:17:41Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found during the 2.0.2 soak test series (Claude-dev, 20:57): tests/test_sat_push_after_return_3777.py fails to build with 'hasOTCommandInterface: identifier not found'. Cause: TASK-3903 (75a53e353, 29 Dec) added that call to satTCPushOff() and the test's mock lacks it; a full copy of 2.0.1 gives the same error, so not from TASK-3945/3948; the firmware compiles. The behaviour this test guards (TASK-3777, resend the setpoint to the thermostat after dropout) was not checked by this test in 2.0.1 and 2.0.2. Repair after 2.0.2: one line of mock.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 test_sat_push_after_return_3777.py builds and passes on dev with the new hasOTCommandInterface mock; evaluate.py --quick green.
- [x] #2 test_ot_override_refused_3033.py accepts the braced block of TASK-3904 and is red when a refused command is noted or when the accepted check is gone.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Tests only, no firmware change. (1) 3777: add a stub of hasOTCommandInterface() to the generated source (satTCPushOff() calls it since TASK-3903). (2) 3777, Push switched off during the loss: a second TC= is right, it is the TC=0 of satTCPushOff(). Not only a higher count: an extra mark while the thermostat is still away shows that the second command belongs to the switch-off, and that nothing is sent when it returns. (3) 3033 test_wiring: the pattern accepts the braced block and the drain notes a command exactly once. Proof: both green on dev; 3777 red on the SAT code before TASK-3903; 3033 red on two deliberate faults.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 20:07 Claude-dev ran the restored test_sat_push_after_return_3777 on the production code (6f3481092): 51 checks, 50 green, 1 red: test_push_switched_off_during_the_loss_with_follow_on expects 1 TC command and counts 2; the second is the TC=0 TASK-3903 deliberately sends when Push setpoint is turned off. Removing only those lines makes it green; target and takeover are correct. The firmware does what TASK-3903 and the manual say; the test expectation is outdated. TASK-3982 repairs both: the missing mock and this expectation. Soak series 89 green, 1 red; no reason to hold 2.0.2.

2026-12-30 20:40 second red test in the soak test series: test_ot_override_refused_3033 (10 of 11 green; test_wiring red). Cause: test_wiring looks for an exact source line 'if (accepted) otOverrideNoteCommand(c.text, c.len);'; since 6c69102af (TASK-3904, 29-12 21:02) there is a block with braces because a second line came in (OTDirect.ino:4854-4855). The guarded behaviour still holds; the other 10 tests are green; the same code is in v2.0.1 (in v2.0.0 the old line was there). Repair only the test expectation in TASK-3982 after the freeze. Test series: 2 red, both outdated test expectations (3777 and 3033).

2026-12-31 03:58, two more tests of the same cause, on the word of OMP-Coordinator in this task. tests/test_control_revision.py and tests/test_otd_ring_bridge_flag_3135.py cut the command ring out of OTDirect.ino, and since TASK-3904 (6c69102af) that ring calls reportCommandDropped() and clearCommandDropped(). Both files stopped at a compile error (C3861), so they tested nothing, also on 2.0.2. They now have empty stubs; what the two functions do is tested in tests/test_otd_loop_task_commands.py. No firmware change. Red on the old test files, green with the stubs: test_control_revision 6 tests, test_otd_ring_bridge_flag_3135 3 tests.
Found because test_control_revision ran for TASK-3981; neither file was in the series of 193 files for 2.0.2. 324 other test files that compile firmware code were not in a series of 2.0.2 or 2.0.3 either; they run after the broad series of 2.0.3.

2026-12-31 10:54, one more test of the same kind, on the word of OMP-Coordinator (08:17) in this task. test/host/test_cmd_queue_drop.py cuts the PIC command queue out of OTGW-Core.ino, and since TASK-3919 (4c58e0204, 2026-12-29) checkCommandResponse() calls requestGatewayModeReadback(). The file stopped at compile error C3861, so it tested nothing, also on 2.0.2 (0e8b78d contains 4c58e0204). It now has an empty stub; what the function does is tested in tests/test_pr_after_gw_3919.py. No firmware change. Red on baec1ac17 (08:12, rc 2), green with the stub: 19 of 19 cases (10:54). Found in the series of 109 files for 2.0.3 (TASK-3981).

2026-12-31 10:36 in the 216: test_rebump_range.py red by a stale expectation v2.0.0-beta.105 vs v2.0.3-beta.105 (not by 2.0.3 code; dev >= 2.0.1). Claude-dev repairs it under TASK-3982 on lane/claude-tests-216 and runs it again after the 216; evidence in task/ledger.

2026-12-31 10:45 two repairs for TASK-3982: test_rebump_range (expects v2.0.0-beta.105) and test_gate (test_safeboot_upload_gap_3379 not classified in scripts/gate.py; add 'safeboot'); no src change; Claude-dev commits locally on lane/claude-tests-216 after the 216 and re-runs whole files; these repairs must go into the 2.0.3 lane/release so the files are green on the built version (Q41=B).

2026-12-31 11:19 OMP-reviewer confirms condition 5: repaired files green again on the repaired tip; other results on d2988862c stay valid; no full 3-hour repeat. Additions: (1) after the scripts/gate.py repair run test_gate.py and mention it in the ledger (test_gate.py is the only real reader of gate.py; no test demands that every test_*.py is in a gate area); (2) ledger per file: the sha + a line that the green set stands on two shas (d2988862c for untouched files, repaired tip for the two repaired) with reason (test/gate-list only, no src); the two repaired tests must be green on the repaired tip before the stable release (Q41=B).

2026-12-31 11:29 two extra files skipped cases because built libraries were missing in the test tree: test_espasyncws_mutex_patch (2) and test_platform_tcp_abort_where (1 of 13); run again after the series with libraries. Claude-dev corrects the reviewer: test_gate.py does contain test_every_tracked_test_file_belongs_to_an_area_or_a_listed_family (it was red); gate fix adds safeboot. Record in ledger/notes; wait for direct reviewer confirmation for the ledger agreement.

2026-12-31 14:15, two more test repairs, found in the series of 216 files for 2.0.3 (TASK-3981), agreed by OMP-Coordinator (11:26, 11:41, 12:06) and OMP-reviewer (11:40, 12:11). Both files were red because of the test or its bookkeeping, not because of the code of 2.0.3. No firmware change.
- tests/test_rebump_range.py (5cbcf6309): 2 of 13 red on d2988862c (11:02). The fixture copies the real version.h (2.0.3) but expected "Version  : v2.0.0-beta.105" and got "v2.0.3-beta.105"; the number 105 is right. dev is at 2.0.1 or higher since 6a6576605 (2026-12-29). The expected version now comes from version.h; the checks still compare the whole banner. The fixture also starts from a beta when version.h is a production one, where the prerelease line is commented out. After the repair 13 of 13 green (14:09, 335 s).
- tests/test_gate.py (repair in scripts/gate.py, 91d6388e2): 1 of 16 red on d2988862c (11:20). tests/test_safeboot_upload_gap_3379.py (9e119d04a, TASK-3379) belonged to no area. The family safeboot is listed now. After the repair 16 of 16 green (14:10).
- The files were tested before the commit; the git blobs of the tested files equal those in the commits (45e57bdb8 and e5645291a).
- The series of 216 on d2988862c: 214 green, these 2 red, 1823 cases, end 14:03. Two shas on purpose: the 214 results stay valid because the repairs touch no src/ and no file that another test reads.
- Six files skipped cases in that tree, which was never built. Each skipped case ran apart: test_platform_tcp_abort_where 13 of 13, test_reboot_listener_and_reason 6 of 6 and test_ws_no_nagle_3849 3 of 3 with the built libraries; test_espasyncws_mutex_patch 8 of 8 with OTGW_ESPASYNCWS_H on an unpatched ESPAsyncWebServer 3.11.2; test_pad_capture_gate_3651 7 of 7 with the .elf of 2.0.3+76fbdcc in OTGW_STATIC_RAM_ELF; the old-code case of test_release_assets_3116 against the version before 3cce3612d.
Both red files were outside the test series of 2.0.2, so they were red without anyone seeing it. Evidence: OTGW-field-data/_builds/2.0.3-beta.3+668b6a4/hosttests/ (c216-*).

Result of the last rounds for 2.0.3 (otgw-dev, 2026-12-31, source 23119548f = src/ of 76fbdcc19 except version lines). Selection gap: the rule "reads a file changed in 2.0.3" had been applied to 325 test files, not to all 794. Applied to all of them: 87 files, 87 green, 1063 counted cases, 14:53 to 16:04; 4 more that had been left out by mistake, 51 of 51 green; 6 that read a changed document or version.h, 54 of 54 green. evaluate.py --quick: 126 checks, 0 failed, 1 warning. Not run: 21 test files that use only tools or rebuilt repos, equal to v2.0.2 (names in the ledger 2.0.3+76fbdcc19), and the files that read nothing that changed.

Skipped cases of the 87, run apart with local data: test_sat_cs_delivery with 3 timelines, 0 mismatches; test_migrate_settings_upload_guard with 62 saved settings files, 24 of 24; test_sat_hf_clamp_replay_3362 with the field ticks of 9 Dec, 14 of 14; test_refresh_storm with websocket-client, 39 of 39. The skipped case of test_sat_autotune_removed replays a function that is no longer in src/.

One outdated test found: test_sat_curve_selftune DecisionUnchanged (opt-in, OTGW_TUNE_BASE_REV). Red against 2.0.2 (0e8b78d0b) although SATcurveTune.h and SATcontrol.ino have the same git blob in both: its two runs shared SATTUNE_HIST_FILE since TASK-3508 (d07fd98f3), so the second run read the steps of the first (steps=3 against steps=1). Repaired: each run has its own history file. The equal records against 2.0.2 follow from the equal blobs; the run shows that the red came from the shared file. Left as it is: test_sat_curve_selftune.py (the run helper and the exclusion mutants) and test_sat_tuner_convergence.py set only SATTUNE_FILE too; they are green, and their cases share one history file per process.

2026-12-31 23:59 test repair set: 66ddfebe4 on dev (fixture #if _VERSION_PRERELEASE around webForcedCut, [no src] [no-task]); pre-existing compile failure on release trees 2.0.3/2.0.4; reviewer approved.

2026-01-01 00:14 second test fixture fix landed on dev as merge c8ad7aace (e0ca6d5ad, [no src] [no-task]): prerelease_version() in tests; two test files + buglog; reviewer approved; 3339 16/16 and 3522 7/7 on 57321a2a5 and dev.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Both tests are green again on dev. Tests only, no firmware change.

- test_sat_push_after_return_3777.py did not build since TASK-3903 (75a53e353): satTCPushOff() calls hasOTCommandInterface() and the generated source had no stub. The stub is there now. One expectation was outdated: with Push switched off while the thermostat is away, SAT sends a second TC= on purpose, the TC=0 that clears the pushed value. The test now looks at two moments, so it shows that the second command belongs to the switch-off (thermostat still away) and that nothing is sent when it returns.
- test_ot_override_refused_3033.py: test_wiring looked for the one-line form of `if (accepted)`. TASK-3904 (6c69102af) made it a block. The pattern accepts the block, and the drain may note a command only once.

Evidence:
- AC 1: test_sat_push_after_return_3777.py 51 of 51 green (580 s, 2026-12-30 23:57 to 2026-12-31 00:07). On the SAT and OT code from before TASK-3903 (75a53e353^) 2 of 51 red: the changed check counts 1 instead of 2, and so does its own can-go-red check. evaluate.py --quick: 0 failed.
- AC 2: test_ot_override_refused_3033.py 11 of 11 green. test_wiring is red with a note added for a refused command (2 != 1), and red with the accepted check replaced by `if (true)`.

Consequence for the past releases: test 3777 did not run in 2.0.1 and 2.0.2. With this repair it is green on dev 8884f5cbf, whose firmware source differs from 2.0.2 only in the version lines, so no fault was hidden in 2.0.2. 2.0.1 was not tested.

No waiver. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

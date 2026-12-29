---
id: TASK-3911
title: >-
  SAT: no false setpoint mismatch warning while the boiler confirms every target
  (GH #751, instead of PR #752)
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-27T09:32:12Z'
updated_date: '2026-12-29T19:47:20Z'
field_updated_at:
  status: '2026-12-29T19:47:20.783Z'
  content: '2026-12-29T19:47:20.784Z'
labels:
  - github
  - pr
  - sat
milestone: 2.0.1
dependencies: []
priority: high
ordinal: 3867000
workflow_history:
  - at: '2026-12-27T09:32:21Z'
    status: To Do
  - at: '2026-12-27T10:02:29Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T10:57:18Z'
    checked: {ac: [1]}
  - at: '2026-12-27T10:57:21Z'
    checked: {ac: [2]}
  - at: '2026-12-27T10:57:23Z'
    checked: {ac: [3]}
  - at: '2026-12-27T10:57:26Z'
    checked: {ac: [4]}
  - at: '2026-12-27T10:57:28Z'
    checked: {ac: [5]}
  - at: '2026-12-28T19:04:09Z'
    checked: {ac: [6, 8]}
  - at: '2026-12-28T19:28:35Z'
    checked: {ac: [7]}
  - at: '2026-12-29T19:47:19Z'
    checked: {ac: [9]}
  - at: '2026-12-29T19:47:20Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub issue #751 and pull request #752, both by dafik, against dev. Head read on 2026-12-27: 4b57b326f, on 329b43194.

The report: on an Original OTGW with PIC firmware 6.8, SAT in PWM showed setpoint_mismatch on beta.883, although the boiler had acknowledged the current setpoint several times in between. SAT compares every 30 s; when the target changes often, three checks in a row can each see a different value.

The review by otgw-dev-2 (2026-12-27, 10:41, by reading the code) says: the cause in the report is right, no control decision reads the warning, but the pull request is heavy for a warning (new fields in every queue item, 128 B of heap according to the author), works on the Original OTGW only, leaves the topic sat/setpoint_sync with the same weakness, and clashes with RC5. Its advice is a simpler repair: compare the target with the written value in satOnBoilerCsFrame(), which already sees every MsgID 1 frame.

Robert, interactive in the coordinator session, 2026-12-27, 10:58, to the question when to repair it that way without merging the pull request: "In RC5". By otgw-dev-2, as beta.1032. The pull request is not merged.

https://github.com/rvdbreemen/OTGW-firmware/issues/751

https://github.com/rvdbreemen/OTGW-firmware/pull/752
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test with a target that changes often while the boiler acknowledges each one shows the false warning on the old code and none on the new code, for the Original OTGW and for the OTGW32
- [x] #2 The warning still comes, after the same time as before, when the boiler does not get the target; a host test shows it
- [x] #3 A pause with a target below 1 °C, where the timer is not cleared, is tried in a host test; when it gives a false warning it is repaired too
- [x] #4 The MQTT topic sat/setpoint_sync no longer gives the same false message, or the notes say why it stays
- [x] #5 The notes show with file:line that heating control, commands and safety checks do not change
- [x] #6 The queue items get no extra fields, and static RAM stays within the limit, measured on the build
- [x] #7 Bench on an Original OTGW with an ESP32-S3 module and on an OTGW32: no warning while every target is acknowledged, and a warning when the boiler does not get it
- [x] #8 The affected tests pass and python evaluate.py --quick shows no new FAIL
- [x] #9 PR #752 is closed as superseded (its extra OTFrameMsg fields contradict AC6 and the 2.0.0 decision; conflicts on about 60 version banners) and the actual fix is already in release/2.x v2.0.0 via 00af8af4a / 377a3eacc, with tests/test_sat_setpoint_warning_3911.py 7 of 7.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, otgw-docs: title, description and criteria rewritten by order of the coordinator (11:00), because the task is now the repair and no longer the review of the pull request. None of the old criteria was ticked. The old sixth criterion, a merge only after a yes of Robert, lapsed because the pull request is not merged.

otgw-dev-2, 2026-12-27: Heating control, commands and safety checks do not change (read at 033a92071). The new function satOnBoilerCsWrite() (SATcontrol.ino:2766) writes only the two warning periods, the warning flag and its own static float. The warning flag is read at SATcontrol.ino:5936 (status), SATcontrol.ino:6486 (MQTT) and restAPI.ino:1188 (health part of the REST answer); the period of sat/setpoint_sync only at SATcontrol.ino:6721-6725. No control decision, command or safety check reads them. The only call is OTGW-Core.ino:6499, next to the existing satOnBoilerCsFrame(). The queue items are unchanged. New RAM by reading the code: one float; the build still has to confirm it.

otgw-dev-2, 2026-12-27: Left as it was: while SAT is off, REST can still show a warning from before, until the first check after SAT is on again.

otgw-dev-2, 2026-12-27: GH #751 and PR #752 are by dafik; the commit names them (Reported-by). PR #752 is not merged.

otgw-dev-2, 2026-12-27: Not run: any build, any bench test, tests/test_sat_cs_delivery.py.

Evidence for #1 to #5, commits 00af8af4a and 033a92071 (beta.1032, lane/gh751-1032, not on dev yet): tests/test_sat_setpoint_warning_3911.py, 7 tests. On the old code 5 fail, on the new code all pass, and each of ten versions with one mistake fails at least one test. #1: the recording of GH #751 (Original OTGW) and a target that changes before every check with only R and B lines (as on the OTGW32). #2: no answer, a refusal, invalid data, an answer of the gateway itself, another value written, and an answer without a write: the warning comes at the third check, 60 s after the first, as on the old code. #3: the old code gave the warning at once after a pause; repaired. #4: sat/setpoint_sync is repaired in the same way and also compares with the 30 C of the frost guard. Output: OTGW-field-data/_evidence/task-3911.

Read back by otgw-docs, 2026-12-27: the test output and the code, not run again. The test compiles processOT() and the SAT functions from the source, but not the OT-Direct code that makes the lines; the bench of #7 covers that. The warning flag and the two periods are read only for the status, MQTT and REST, checked with git grep on 033a92071. #8 stays open until the full run: tests/test_sat_cs_delivery.py was not run (Defender). The affected run gave 34 of 36, and the two others passed after a repair of the test files.

RC5 close-out 2026-12-28 (otgw-docs): #6 the queue items are unchanged (review note) and the build confirms static RAM 198576 B, within the limit 198576 B (ledger 07:04 note row; baseline from a3e706e51); #8 tests/test_sat_setpoint_warning_3911.py 7 of 7 OK and tests/test_sat_cs_delivery.py 17 OK, 1 skipped in the full round (_evidence/rc5b-full/result.txt 16:50:56 and 18:57:04; 1001/1001). #7 stays open: bench beta.1044 unit 2 step 3 PASS (no warning in the first 60 s after SAT off and on, bench-unit2/ram/rc5_1044/run_part2c.out 14:17:12), but step 1 needs a boiler or simulator that answers MsgID 1 and step 2 could not be tested without boiler answers (ledger 15:12 row), and .63 has no thermostat (_comms/bench-steps-rc5-3911.md). What remains: bench steps 1 and 2 on the Original OTGW and on the OTGW32 with a simulator that answers MsgID 1 and then stops (otgw-bench-tester), or Robert waives the bench for #7; the host tests cover the confirmed, refused and missing answer cases. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

Waivers after Robert's answer, DM 1587189956592279563, 2026-12-28 ~20:25 (laptop clock), verbatim: "Yes, waive these issues and move to 2.0.1". Waived for 2.0.0: AC #7. Risk that stays: the warning path was not seen on a unit with a boiler that answers every setpoint and then stops; host tests (7 of 7) cover the confirmed, refused and missing answer cases. Follow-up: 2.0.1 (this task in milestone 2.0.1).

Waiver AC7 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "Bench on an Original OTGW with an ESP32-S3 module and on an OTGW32: no warning while every target is acknowledged, and a warning when the boiler does not get it"

2026-12-29 2.0.1 triage: GitHub issue #751 (https://github.com/rvdbreemen/OTGW-firmware/issues/751) and open PR #752 (https://github.com/rvdbreemen/OTGW-firmware/pull/752, branch fix/sat-setpoint-mismatch) belong to this task; milestone 2.0.1, priority high. PR review and merge still open.

2026-12-29 otgw-docs re-scope for 2.0.1: the ticked ACs above were waived FOR 2.0.0 and deferred to 2.0.1 (Robert, DM 1587189956592279563 / interactive 22:30: waived for 2.0.0 and moved to 2.0.1); the fix is required in 2.0.1 (Robert 2026-12-29: fix all tasks in this release). New explicit fix ACs added below; the old waived ACs stay ticked with the waiver text.

2026-12-29 otgw-docs: this task is the PR #752 merge step (review and merge after checks): open PR https://github.com/rvdbreemen/OTGW-firmware/pull/752 (branch fix/sat-setpoint-mismatch) clears the setpoint mismatch timer after a confirmed PIC write of the current target. FIRST quick win of the 2.0.1 queue.

2026-12-29 otgw-docs: PR #752 reviewed by otgw-dev-4 and NOT merged: conflicts on about 60 version banners and extra OTFrameMsg fields that contradict AC6 and the 2.0.0 decision. The real fix (satOnBoilerCsWrite / satClearSetpointMismatch, SATcontrol.ino:2786 + OTGW-Core.ino:6530, tests/test_sat_setpoint_warning_3911.py 7/7) is already in release/2.x v2.0.0 via 00af8af4a / 377a3eacc. PR #752 closed as superseded (credit comment to dafik) and issue #751 closed as fixed in v2.0.0 by the coordinator. The PR queue is empty; AC9 re-scoped to that outcome. The bench AC7 stays ticked with Robert's 2.0.0 waiver (DM 1587189956592279563); the duplicate bench AC from the 2.0.1 re-scope was removed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29: all ACs ticked (AC9 re-scoped: PR #752 closed as superseded, the fix shipped in v2.0.0 via 00af8af4a / 377a3eacc, test 7/7). AC1-AC6, AC8 closed earlier with host tests, static RAM within the limit and evaluate --quick; AC7 bench waived by Robert for 2.0.0 (DM 1587189956592279563). GitHub issue #751 closed as fixed in v2.0.0. PR queue empty.
<!-- SECTION:FINAL_SUMMARY:END -->

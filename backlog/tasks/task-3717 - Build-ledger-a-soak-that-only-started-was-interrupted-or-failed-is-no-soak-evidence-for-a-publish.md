---
id: TASK-3717
title: >-
  Build ledger: a soak that only started, was interrupted or failed is no soak
  evidence for a publish
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T17:11:59Z'
updated_date: '2026-12-24T20:57:58Z'
field_updated_at:
  status: '2026-12-24T20:51:37.667Z'
  content: '2026-12-24T20:57:58.754Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3680000
workflow_history:
  - at: '2026-12-24T18:57:38Z'
    from: Done
    status: In Progress
  - at: '2026-12-24T20:51:37Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 8]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
soak_problem() in scripts/buildledger.py accepts a soak line that only announces a start, so 'build ledger check --for publish' can pass on a soak that never finished (reproduced by otgw-dev-2 on the beta.736 ledger on 2026-12-22: both SOAK START lines are accepted, the first run was cut off after 45 minutes).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A soak line counts only with the result PASS in capitals and its length: 15 min for a beta or release candidate, 75 min for a stable release, from one place in the code. START, INTERRUPTED and FAIL never count
- [x] #2 Per unit the last finished soak of the published binary decides: a FAIL after a PASS is refused until a later PASS on the same unit, or a waiver line written after the FAIL
- [x] #3 A bench line with FAIL, START or INTERRUPTED is no evidence; it does not block when another bench line is good
- [x] #4 A test is red on the old script for a soak that only started, a soak with FAIL, a PASS followed by a FAIL and a bench with FAIL; a line with "no FAIL" and the lines of the beta.855 ledger pass
- [x] #5 A refusal quotes the line it read and says why
- [x] #6 All ledgers are checked with the old and the new script and the differences are listed; no old ledger is changed
- [x] #7 beta_publish.py is checked for the same hole and takes its minutes from buildledger.py
- [x] #8 A waiver line replaces a soak only when it names the soak; any other waiver line does not. Red on the old script: the waiver of RC2, which is about a red test, counts as a soak waiver. beta_publish.py --soak-waiver still works with a line that names the soak
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Added on the coordinator's order 2026-12-22: a bench line with START, INTERRUPTED or FAIL never counts (own test, red before). It needs no PASS and a later bench FAIL does not cancel an earlier bench line. Checked: publish tests test_beta_publish 83, capture 12, pages 6 OK; read_verdict in beta_publish.py already needs verdict PASS and 60 min (its sha256 line is optional). Published ledgers, old against new: 694, 732, 736 unchanged; 706 was refused before (15 min line, no class small) and is refused now; no ledger changed. Not changed: any waiver row, whatever it is about, still counts as a soak waiver.

2026-12-24: the first version (7e2ff09dd, 22 December, lane/task-3717) never landed. It is reworked on the order of the coordinator (19:51) for the soak times of 24 December, and lands with TASK-3810. The criteria above replace the six of the first version; the text above this note and the Final Summary are about that version.

AC8 is new. Robert, interactive in the coordinator session, 20:09 on 2026-12-24, on the waiver that counts for any subject: "Ja, nu meteen".

Known result of the old rule: of 176 ledgers, compared with the old and the new script on 2026-12-24, four published ones would now be refused. beta.586: its soak line does not name a length in min. beta.588 and beta.642: no soak line with PASS in capitals. beta.609: no soak line, only a waiver about a bench check of TASK-3413. No ledger was changed.

Choices: a FAIL on one unit is not repaired by a PASS on another unit; a bench line with FAIL does not block next to a good bench line, because one ledger holds benches of many features. Both approved by the coordinator, 2026-12-24 19:57.

Correction, 2026-12-24 21:58: the list of four above was compared with the version of TASK-3810, not with the script on dev. Against dev 10 of 179 ledgers would now be refused. No PASS in capitals: 588, 629, 642, 698, 705, 706, 767 (767 says GESLAAGD). No length in min: 586. No soak line, only a waiver about something else: 609. 774: its second soak line says PASS and also repeats the FAIL of the first run, and a line with both counts as FAIL. 642, 706, 767 and 774 hold a PUBLISHED line. No ledger was changed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A soak or bench line counts for a publish only with a good result, and a waiver replaces a soak only when it names the soak.

AC1: result_of() and soak_problem(); 15 and 75 min stand once, in buildledger.py. Tests: started only, FAIL, no result, no minutes, too short.
AC2: test_a_pass_followed_by_a_fail_is_refused, _a_pass_after_the_fail_counts_again, _a_pass_on_another_unit_does_not_repair_a_fail, _a_waiver_lifts_what_was_written_before_it.
AC3: test_a_bench_line_that_failed_or_only_started_is_refused and _a_failed_bench_of_one_feature_does_not_block_next_to_a_good_one.
AC4: the class SoakNeedsAResult has 17 tests. Twelve are red on the script without this change and all 17 are green with it. "no FAIL" and the lines of the beta.855 ledger pass.
AC5: the tests look for the quoted line and the reason in the refusal.
AC6: 179 ledgers compared with the script on dev: 10 would now be refused, reasons in the notes. Four of them hold a PUBLISHED line: 642, 706, 767 and 774. No ledger was changed. The ledger of beta.861 passes.
AC7: beta_publish.py already asked for verdict PASS; it now takes its minutes from buildledger.py (test_beta_publish_takes_the_minutes_from_here).
AC8: test_a_waiver_about_something_else_is_no_soak_waiver is red on the script without only this rule. The five SoakWaiver tests of beta_publish.py --soak-waiver are green with a line that names the soak.

Runs: test_buildledger 61 OK, on the final code. test_beta_publish 82, one red: it expected the old refusal text of TASK-3810; corrected, and its class LedgerGate ran again, 5 OK. The whole file was not run again after that correction of one test line. Seven more publish test files: 109 tests, 1 skipped, no failure; they ran before the repair of the name ino.bin.

Limits: beta_publish.py was tested with a stand-in for GitHub, not with a real publish. The word soak decides, not the meaning of the waiver. A line with both PASS and FAIL is read as FAIL, also when the FAIL is about an earlier run (beta.774). A check of an old ledger uses the new rule.
Evidence: OTGW-field-data/_comms/evidence-20261224/3810_users.log and 3717_rest.log.
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-3810
title: >-
  Build ledger: buildledger.py add refuses a build line without a githash or the
  sha256 of the .ino.bin
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-24T08:18:33Z'
updated_date: '2026-12-24T20:57:56Z'
field_updated_at:
  status: '2026-12-24T20:51:22.506Z'
  content: '2026-12-24T20:57:56.704Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
references:
  - scripts/buildledger.py
priority: medium
ordinal: 3766000
workflow_history:
  - at: '2026-12-24T08:18:34Z'
    status: To Do
  - at: '2026-12-24T14:47:08Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T20:51:22Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3, 4, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
python scripts/buildledger.py add <build> <who> build "<fact>" writes any text. Only check --for publish looks if the build lines name a githash, the .ino.bin and its sha256 (check_for_publish()). A build line without the checksum is then found at the moment of publishing (seen on 2026-12-23, from the retro of that day). The add command must refuse such a line at once and say what is missing.

Robert, interactive in the coordinator session, answer received about 08:57 on 2026-12-24: "Logregel weinig geheugen, Bouwlogboek controleert, Eén regel voor getallen" (all three small tasks chosen).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 add with type build and a fact without a githash, without .ino.bin or without a sha256 prefix writes nothing, ends with an error code and names what is missing with one good example line
- [x] #2 A complete build line is written as before, and the other line types are not checked
- [x] #3 add and check --for publish use one shared rule for what a complete build line is
- [x] #4 A test in tests/test_buildledger.py is red on the old script and green on the new one, one case per missing part
- [x] #5 A guide or skill that shows a build line shows a complete one
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. One rule build_line_problems() in scripts/buildledger.py, used by add() and check_for_publish(). 2. Tests per missing part, red on the old script, green on the new one. 3. Complete example line in docs/guides/agent-build-and-bench.md. No open source search: a few lines of project rule.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Built: one rule, build_line_problems(), for add and for check --for publish. Old ledgers are not rewritten; only a new incomplete build line is refused. Consequences: the publish check judges an old ledger with the new rule (582 and 695 differ, neither was published), and any checksum after the word sha256 counts at add, also one of another file; check with --sha compares it with the published binary. Red: 6 failures on the old script; green: 43 tests of tests/test_buildledger.py.

Correction, 2026-12-24 21:58: the difference on 582 and 695 in the note above came from the first dot in .ino.bin, which the first version asked for. That is repaired; no ledger differs from the script on dev.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
buildledger.py add now refuses an incomplete build line at once and says what is missing.

AC1: test_add_refuses_a_build_line_without_a_githash, _without_the_ino_bin, _without_the_sha256 and test_add_names_everything_that_is_missing.
AC2: test_complete_build_lines_are_written_and_other_types_are_not_checked.
AC3: build_line_problems() is the one rule for add and for check --for publish; test_add_and_check_judge_the_same_line_the_same_way.
AC4: 6 failures on the old script, green on the new one.
AC5: docs/guides/agent-build-and-bench.md shows a complete build line.

Users of the script: test_buildledger 61, test_field_proof 31, test_gate 15, test_ledger_backup 9 and the publish tests green. One publish test expected the old refusal text and was corrected (LedgerGate, 5 OK after it).

The name counts with and without the first dot (ino.bin or .ino.bin), as in the old rule: the first version asked for the dot and refused the build line of beta.861. Red and green in test_the_name_without_the_first_dot_is_complete. With that repaired, no result of 179 ledgers differs from the script on dev.

Limits: old ledgers are not rewritten. At add any checksum after the word sha256 counts, also one of another file; check with --sha compares it with the published binary.
Evidence: OTGW-field-data/_comms/evidence-20261224/3810_users.log and 3717_rest.log.
<!-- SECTION:FINAL_SUMMARY:END -->

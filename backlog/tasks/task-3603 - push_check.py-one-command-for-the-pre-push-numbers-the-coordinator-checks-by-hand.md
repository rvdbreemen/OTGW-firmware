---
id: TASK-3603
title: >-
  push_check.py: one command for the pre-push numbers the coordinator checks by
  hand
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T09:58:10Z'
updated_date: '2026-12-23T07:54:39Z'
labels:
  - tooling
  - tests
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3600000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
One command that does what the coordinator now checks by hand before a push GO: fetch, left-right count against origin/dev, diff stat, counts of added lines with a dash, an IPv4 address, a unit id or a local path, gitlinks, src or tests files in docs commits, and a flag for paths outside backlog/tasks. Output is one verdict line plus the numbers; exit code 0 or 1. It imports scripts/check_push_gate.py and does not copy its logic. It supports the coordinator and never replaces judgement.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 push_check.py prints one verdict line plus the numbers and exits 0 on a clean commit and 1 on a commit with a finding
- [x] #2 A deliberately wrong commit (dash, IPv4, gitlink, src file in a docs commit, path outside backlog/tasks) makes it fail, and a clean commit passes; shown red then green
- [x] #3 A run over the last 200 commits gives no false positive beyond the known history findings of check_push_gate.py --last 200
- [x] #4 The script imports the logic of scripts/check_push_gate.py and a test fails when it carries its own copy of the patterns
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-20 otgw-docs: scripts/push_check.py plus tests/test_push_check.py (11 cases on a fixture repository with a fake origin/dev). It loads scripts/check_push_gate.py through importlib and uses its _git, rev_list and run, so the hook and the report cannot disagree; a test fails when push_check.py carries a pattern of its own. RED against a stub that always says OK: 10 failed, 1 passed (the one that passes checks the stub has no own pattern). GREEN on the script: 11 passed, 13 with test_docs_no_em_dash. Verdicts: OK, REFUSE (dash, unit id, IPv4, path, gitlink, src or tests in a docs commit), REBASE (behind), NOTHING (0 ahead), ERROR (fetch or base missing); exit 0 only for OK; --taskfile-only also refuses a path outside backlog/tasks.

200-commit run (base = the 201st non-merge commit of origin/dev, 218 non-merge commits in range, 2 min 23 s on a loaded machine): REFUSE with dash 17, IPv4 9, path 1, codeindocs 62 in 8 commits. Reading each hit: all are real findings in history (task titles 3578 to 3584, the TASK-3416 note, commit 67f86848f with 64 src files in a docs commit, dashes and an address in src, an ADR and a review) EXCEPT one class that is a false positive by design: commit 0f7d16879 (TASK-3460) adds scripts/check_push_hygiene.py and tests/test_push_hygiene.py, which name the patterns as fixtures, like check_push_gate.py does; they are not in the ALLOW list of check_push_gate.py. Proposed, not done here (it relaxes a gate, so it needs the coordinator tooling slot): add those two paths to ALLOW with the reason. Not verified: the two scripts of TASK-3460 are a second hygiene check; whether it should stay beside the gate is the coordinator's call.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 to AC4: scripts/push_check.py gives one verdict line and uses the logic of scripts/check_push_gate.py. tests/test_push_check.py rerun 2026-12-23 on 81f2e2cf7: 11 tests OK; tests/test_push_hygiene.py 23 OK.
Not done: allowing the two TASK-3460 fixture files in the gate is a separate choice of the coordinator.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

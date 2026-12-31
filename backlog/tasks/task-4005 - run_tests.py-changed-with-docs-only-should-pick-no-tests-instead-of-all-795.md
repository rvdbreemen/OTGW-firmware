---
id: TASK-4005
title: run_tests.py --changed with docs only should pick no tests instead of all 795
status: Done
assignee:
  - '@claude-docs'
created_date: '2026-12-31T14:00:00Z'
updated_date: '2026-12-31T15:40:00Z'
labels:
  - tests
dependencies: []
priority: low
field_updated_at:
  content: '2026-12-31T15:28:41.977Z'
workflow_history:
  - at: '2026-12-31T15:28:41Z'
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From TASK-3389 (2026-12-31): run_tests.py --changed with only docs changed finds nothing and then selects all 795 test files, the double work the task removes. Fix --changed to pick no tests for docs-only changes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 run_tests.py --changed with only docs changes runs no tests.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 15:07 assigned to Claude-docs (light tests work); she is free.

2026-12-31 Claude-docs: with only docs changed --changed runs no test, prints 'only docs changed (N files): no tests run' with the place of the docs checks, and exits 0. Not docs: scripts on an ignored path (.py, .sh, .js, .mjs and so on) and everything but .md in .claude/; those still run the full suite, and so does no change at all. Also repaired: git put names with an accent in quotes, so such a task file was not seen as docs (core.quotepath=false). Proof: tests/test_run_tests_changed_docs_only.py on a real git repository with a fixture test, 3 of 6 red on the old run_tests.py, 6 of 6 green now. Last 200 non-merge commits of dev: 176 changed only ignored paths (full suite before, no tests now), 0 scripts missed. test_run_tests_classify 7, test_run_tests_skip_report 10, test_gate 16, test_submodule_check 4 OK; ci_instruction_gates rc 0; evaluate.py --quick 0 failed. Not verified: a run with --webui; macOS and Linux.

2026-12-31 15:40 landed 9db7bfadd on dev; new test 3/6 red on old, 6/6 green now; test_run_tests_classify, test_run_tests_skip_report, test_gate, test_submodule_check OK; evaluate quick 0 failed; last 200 commits: 176 docs/tasks-only, 0 scripts missed; .claude/ and docs/ not counted as docs; not verified: --webui run, macOS/Linux.
<!-- SECTION:NOTES:END -->

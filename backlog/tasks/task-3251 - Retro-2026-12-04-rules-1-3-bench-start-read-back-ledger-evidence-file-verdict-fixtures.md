---
id: TASK-3251
title: >-
  Retro 2026-12-04 rules 1-3: bench start read-back, ledger evidence file,
  verdict fixtures
status: Done
assignee: []
created_date: '2026-12-04 06:39'
updated_date: '2026-12-04 06:39'
labels: []
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert approved rules 1 to 3 of the 2026-12-04 retro (interactive, 07:34). Repo side only, docs: NAS start read-back and Git Bash path rewrite, ledger evidence rule, known-good/known-bad check for verdict patterns. The script check and fixtures are code and not approved here.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/guides/agent-build-and-bench.md carries the three rules
- [x] #2 tests/test_docs_no_em_dash.py passes
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Three rules added to docs/guides/agent-build-and-bench.md (ledger evidence bullet, new section on NAS runs and verdict patterns). tests/test_docs_no_em_dash.py 2 passed, tests/test_manual_generated.py run. Not done by design: buildledger.py check and verdict fixtures (code, not approved). No bench-tester brief file exists in .claude/agents, so the guide carries the rule.
<!-- SECTION:FINAL_SUMMARY:END -->

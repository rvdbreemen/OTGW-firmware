---
id: TASK-3662
title: 'Backlog guard: shell commands that write a task file by hand are blocked too'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T23:22:22Z'
updated_date: '2026-12-21T23:22:30Z'
labels:
  - tooling
  - agentic
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3648000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Finding F14, first part. backlog-mcp-guard.py received Bash calls but looked only at Edit, Write and MultiEdit, so sed -i, a redirection or an inline script on backlog/tasks/*.md passed. The other parts of F14 (push to main, force-push) need Robert's decision and have their own task. Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13. Robert approved the six improvements in the Cowork session, 2026-12-22: "Ik ben akkoord, voer ze uit".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Redirection, tee, sed -i, perl -i, truncate, dd, cp/mv onto a task file, PowerShell writers and inline scripts are blocked with exit 2 and the CLI hint
- [x] #2 Reading, the backlog CLI (also with such a path or command in a note), git, and rm stay allowed; a payload or command that cannot be parsed is allowed
- [x] #3 tests/test_backlog_guard.py is red on the old hook and green on the new one
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 and AC2: see the test file, which runs the hook as Claude Code does (JSON on stdin). AC3: old hook 31 failures (subtests counted), new hook 9 tests OK. The PowerShell tool is added to the matcher in .claude/settings.json. Limits: a path in a variable or a script file on disk is not seen; it is a guard against habit, not a sandbox. Not verified: a live Claude Code session on Windows with the new hook.
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-3739
title: 'Tools: upgrade Backlog.md from 1.57.4 to 2.0.5'
status: To Do
assignee: []
created_date: '2026-12-23T12:02:24Z'
labels:
  - tools
milestone: 2.0.0
dependencies: []
ordinal: 3706000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed 2026-12-23 11:47: "Upgrade backlog-md to v2". Nothing is installed and nothing migrates before RC1 is on
dev and the coordinator says so. Test results and order: OTGW-field-data/_comms/backlog_v2_plan_2026-12-23.md.
Open for Robert before the install step: global for every project, or OTGW only.
Start after RC1 is on dev; until then only the two install lines are pinned to 1.57.4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 agentic_throughput.py, the done gate, pre-commit and backlog-mcp-guard.py also handle backlog/completed/; a test is red before and green after, among others Done with --force plus archive in one commit.
- [ ] #2 One commit holds only the migration: the v2 data change, the AGENTS.md Backlog block removed, the docs updated; push gate and push_check report 0 findings.
- [ ] #3 After that commit, the tool tests are green and evaluate --quick shows no new failure.
- [ ] #4 The install follows Robert's choice (global or OTGW only); docs name the exact way to call the CLI, with multi-line text on Windows.
- [ ] #5 Every session has rebased its tree and confirmed it; the main tree is levelled.
- [ ] #6 The MCP entries that v2 makes dead are removed by Robert, or he says to keep them.
- [ ] #7 The way back (revert the migration commit, 1.57.4) is written in docs/guides/backlog-cli.md.
<!-- AC:END -->

---
id: TASK-3739
title: 'Tools: upgrade Backlog.md from 1.57.4 to 2.0.5'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T12:02:24Z'
updated_date: '2026-12-23T16:07:50Z'
field_updated_at:
  status: '2026-12-23T16:07:50.025Z'
  assignee: '2026-12-23T16:07:50.025Z'
  content: '2026-12-23T16:07:50.025Z'
labels:
  - tools
milestone: 2.0.0
dependencies: []
ordinal: 3706000
workflow_history:
  - at: '2026-12-23T16:07:50Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 7]}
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
- [x] #1 agentic_throughput.py, the done gate, pre-commit and backlog-mcp-guard.py also handle backlog/completed/; a test is red before and green after, among others Done with --force plus archive in one commit.
- [x] #2 One commit holds only the migration: the v2 data change, the AGENTS.md Backlog block removed, the docs updated; push gate and push_check report 0 findings.
- [x] #3 After that commit, the tool tests are green and evaluate --quick shows no new failure.
- [ ] #4 The install follows Robert's choice (global or OTGW only); docs name the exact way to call the CLI, with multi-line text on Windows.
- [ ] #5 Every session has rebased its tree and confirmed it; the main tree is levelled.
- [ ] #6 The MCP entries that v2 makes dead are removed by Robert, or he says to keep them.
- [x] #7 The way back (revert the migration commit, 1.57.4) is written in docs/guides/backlog-cli.md.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23 otgw-docs: Robert installed 2.0.5 for the whole PC himself (file time 15:46:36). Robert, 16:03, relayed by the coordinator: "Backlog is geupdate, dat heb ik bewust gedaan. Ga door met backlog gebruik. Geen MCP server meer, alleen nog CLI." and 16:06: "Het is juist de bedoeling dat we over gaan naar de nieuwe versie."

What the migration changes, measured on dev 9247c794e in a fresh worktree: 1285 files move from backlog/archive/tasks to backlog/completed with the same content (49 stay in the archive), backlog/config.yml gets backlog_data_version v2.0.2, the Backlog block in AGENTS.md is replaced (removed here: it holds em dashes), an edited task gets field_updated_at.

A read migrates too, and a stopped run leaves a half migrated tree (seen in another worktree: 204 of the 1285 files moved). One lock for all worktrees of a clone: a task create in one of them makes other CLI calls fail with "already in progress" (seen 16:15). An edit also reads the other worktrees and branches: it stopped with "task-3729.3 ... moved in another checkout" (about 16:30), and with "has different text here. Edit the displayed version on branch ..." (16:56) because an old local branch held an unpushed edit of this task. Nothing was changed in either case. Way out: land or remove that branch.

AC1, commit a4745edc1: the new tests are red on 9247c794e and green on the commit; the other tests of those files are green. AC2, commit da456c0dc: 1285 renames with equal content, push gate and push_check 0 findings; the hooks and scripts went in the separate commit before it. AC7: section "What is different in 2.x" in docs/guides/backlog-cli.md.

AC3: evaluate --quick 111 passed, 0 failed. Green on da456c0dc: test_agent_core_block, test_adr_governance, test_backlog_task_id_check, test_commit_msg_backlog_version, test_agentic_throughput_waits. tests/test_gate.py had 1 failure of 15 on da456c0dc, not caused by the migration: tests/test_setup_network_name_3720.py (on dev since 4c9e68046, 09:18) was in no area of scripts/gate.py. Listed there now; 15 of 15 OK, run through the test queue at 16:54.
<!-- SECTION:NOTES:END -->

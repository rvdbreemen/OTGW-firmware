---
id: TASK-3739
title: 'Tools: upgrade Backlog.md from 1.57.4 to 2.0.5'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T12:02:24Z'
updated_date: '2026-12-24T11:53:43Z'
field_updated_at:
  status: '2026-12-24T11:53:43.521Z'
  assignee: '2026-12-23T16:07:50.025Z'
  content: '2026-12-24T11:53:43.521Z'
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
  - at: '2026-12-23T16:42:06Z'
    checked: {ac: [4]}
  - at: '2026-12-23T18:33:05Z'
    checked: {ac: [6]}
  - at: '2026-12-24T11:53:42Z'
    checked: {ac: [5]}
  - at: '2026-12-24T11:53:43Z'
    from: In Progress
    status: Done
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
- [x] #4 The install follows Robert's choice (global or OTGW only); docs name the exact way to call the CLI, with multi-line text on Windows.
- [x] #5 The main tree and every worktree in which a task file is still edited have the migration (commit da456c0dc). Old, quiet worktrees do not count.
- [x] #6 The MCP entries that v2 makes dead are removed by Robert, or he says to keep them.
- [x] #7 The way back (revert the migration commit, 1.57.4) is written in docs/guides/backlog-cli.md.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23 otgw-docs: Robert installed 2.0.5 for the whole PC himself (file time 15:46:36). Robert, 16:03, relayed by the coordinator: "Backlog is geupdate, dat heb ik bewust gedaan. Ga door met backlog gebruik. Geen MCP server meer, alleen nog CLI." and 16:06: "Het is juist de bedoeling dat we over gaan naar de nieuwe versie."

What the migration changes, measured on dev 9247c794e in a fresh worktree: 1285 files move from backlog/archive/tasks to backlog/completed with the same content (49 stay in the archive), backlog/config.yml gets backlog_data_version v2.0.2, the Backlog block in AGENTS.md is replaced (removed here: it holds em dashes), an edited task gets field_updated_at.

A read migrates too, and a stopped run leaves a half migrated tree (seen in another worktree: 204 of the 1285 files moved). One lock for all worktrees of a clone: a task create in one of them makes other CLI calls fail with "already in progress" (seen 16:15). An edit also reads the other worktrees and branches: it stopped with "task-3729.3 ... moved in another checkout" (about 16:30), and with "has different text here. Edit the displayed version on branch ..." (16:56) because an old local branch held an unpushed edit of this task. Nothing was changed in either case. Way out: land or remove that branch.

AC1, commit a4745edc1: the new tests are red on 9247c794e and green on the commit; the other tests of those files are green. AC2, commit da456c0dc: 1285 renames with equal content, push gate and push_check 0 findings; the hooks and scripts went in the separate commit before it. AC7: section "What is different in 2.x" in docs/guides/backlog-cli.md.

AC3: evaluate --quick 111 passed, 0 failed. Green on da456c0dc: test_agent_core_block, test_adr_governance, test_backlog_task_id_check, test_commit_msg_backlog_version, test_agentic_throughput_waits. tests/test_gate.py had 1 failure of 15 on da456c0dc, not caused by the migration: tests/test_setup_network_name_3720.py (on dev since 4c9e68046, 09:18) was in no area of scripts/gate.py. Listed there now; 15 of 15 OK, run through the test queue at 16:54.

Speed of a task edit on 2026-12-23: 345 s at 17:01 (two refused edits before it 263 s and 109 s), 1 to 2 s at 17:40 with about the same number of branches (299) and worktrees (84). At 17:01 a firmware build ran and trees were being migrated; the cause is not known. Not measured further (coordinator, 17:41); measure if it gets slow again.

AC4: installed for the whole PC, by Robert himself (npm global, 2.0.5). docs/guides/backlog-cli.md names the install command and, for multi-line text on Windows, the direct call of cli.js instead of backlog.cmd.

AC6: Robert, typed in the otgw-docs session, 19:32 local 2026-12-23: "Ja", on the question whether otgw-docs may remove the leftover settings of the old Backlog MCP server from three named files. Removed: the mcp_servers.backlog block with its ten tool rules in the Codex config.toml, the rule mcp__backlog__* in the user settings.json, and the same rule plus enabledMcpjsonServers "backlog" in settings.local.json of the main tree. Evidence: a copy of each file was made first; the parsed files before and after differ only in these keys. Not checked: whether the connection message in Claude Code is gone, that shows after a restart; the entry that causes it was not found.

2026-12-24: AC5 has a new text, because since 01:00 only otgw-docs edits tasks, in one separate clone. Robert, interactive in the otgw-docs session, answer read 01:16: "Ja, aanpassen (Recommended)". Risk that stays: who edits a task in an old worktree gets a merge conflict. Old text: Every session has rebased its tree and confirmed it; the main tree is levelled.

AC5 (otgw-docs, 2026-12-24): the 1.x line does not count. Robert, interactive in the coordinator session, 12:49 on 2026-12-24: "Nee, 1.x telt niet mee (Recommended)", for the question whether the 1.x tree wt-1x-beta2 counts for AC5. Checked at 12:35 and 12:53: the main tree has da456c0dc (git merge-base --is-ancestor, true). Of the 117 worktrees, only wt-1x-beta2 has task commits since the migration without having it. wt-3329-707 and wt-ba-gruijter hold uncommitted task edits of 19 and 22 December, from before the migration: old, quiet worktrees.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Backlog.md is on 2.0.5 for the whole PC, the task data is migrated, and tasks are read and written with the CLI only.

AC1: commit a4745edc1; the new tests are red on 9247c794e and green on the commit.
AC2: commit da456c0dc holds only the migration: 1285 renames with equal content; push gate and push_check 0 findings.
AC3: evaluate --quick 111 passed, 0 failed; the tool tests are green on da456c0dc. tests/test_gate.py had one failure that the migration did not cause; it was repaired, 15 of 15.
AC4: installed by Robert himself; docs/guides/backlog-cli.md names the install command and the direct call for text of more than one line on Windows.
AC5: the main tree and every 2.x worktree in which a task file is still edited have da456c0dc, checked on 2026-12-24. The 1.x line does not count, on Robert's answer of 12:49 that day: "Nee, 1.x telt niet mee (Recommended)".
AC6: the old MCP entries in three files were removed on Robert's "Ja" (2026-12-23, 19:32).
AC7: the way back is in docs/guides/backlog-cli.md.

Risk that stays: who edits a task in an old worktree gets a merge conflict.
Not solved: Claude Code still shows a connection message for a server named backlog (seen on 2026-12-24); it is not in the user settings nor in the .mcp.json of the repository, and its source was not found. No waiver. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

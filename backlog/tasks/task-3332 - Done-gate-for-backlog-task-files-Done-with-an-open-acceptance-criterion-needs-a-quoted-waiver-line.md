---
id: TASK-3332
title: >-
  Done gate for backlog task files: Done with an open acceptance criterion needs
  a quoted waiver line
status: To Do
assignee: []
created_date: '2026-12-09T06:04:45Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1297000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: OTGW-field-data/_retro/2026-12-09.md finding 2 (16 tasks reopened on 7 Dec, 17 of 41 close proposals refuted, commit 5881e7974 ticked TASK-3282 AC6 and AC7 on a coordinator order with the literal text unmet). No hook or script checks a Done transition: .githooks has commit-msg, post-checkout, pre-commit and pre-push and none mentions Done or AC state. Proposal: scripts/check_done_gate.py, called from .githooks/pre-commit when backlog/tasks/*.md is staged: if the diff sets status to Done and any '- [ ]' AC remains, the file must hold a line 'Waiver (Robert, DM <id> | interactive HH:MM): "<quote>"' that names that AC number; otherwise refuse and list the open ACs. Soft WARN when an AC is ticked in the same diff without a note line citing evidence. Document the exact line format in docs/guides/backlog-cli.md. Scope: coordinator-own hook. No implementation in this task creation.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red on the parent of 5881e7974 plus its diff with the ACs left unticked and Done set: the gate refuses and lists the open ACs
- [ ] #2 Green on a task file that carries a waiver line naming each open AC number
- [ ] #3 A host test runs the real script on staged task files: red on a copy without the check, green with it; run output quoted
- [ ] #4 docs/guides/backlog-cli.md documents the waiver line format; pre-commit calls the script only when backlog/tasks/*.md is staged
<!-- AC:END -->

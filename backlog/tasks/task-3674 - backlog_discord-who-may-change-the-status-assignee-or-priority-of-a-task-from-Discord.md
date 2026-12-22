---
id: TASK-3674
title: >-
  /backlog_discord: who may change the status, assignee or priority of a task
  from Discord
status: Done
assignee: []
created_date: '2026-12-21T23:25:15Z'
updated_date: '2026-12-22T00:02:19Z'
labels:
  - process
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: medium
ordinal: 3660000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
.claude/commands/backlog_discord.md accepts "move task 42 to in progress", "mark task 42 done" and "assign task 42" from everybody in #dev-sat-mqtt (lines 80 to 81). Line 44 ignores the maintainer for backlog commands. Testers have no admin control since 2026-10-25, but the command table does not repeat that and does not check the author. "Mark done" from Discord also goes around the rule that Done needs evidence.

Robert decides. Options:
A. Only Robert changes status, assignee and priority; anybody else gets a note on the task with the label needs-maintainer-ok.
B. Robert and Sergeant D, the latter for SAT tasks only.
C. As now, everybody in the channel.

Recommendation: A. It is the rule of 2026-10-25 applied to this command.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F16) and chapter 14 (P7, question 1). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert's choice is quoted in the notes
- [x] #2 The command says per intent who may use it, by user id from the people file; listing, showing and searching stay open to everybody in the channel
- [x] #3 "Mark done" from Discord never sets Done: it adds a note and asks the owner for the evidence
- [x] #4 The maintainer is no longer ignored when he gives a backlog command
- [x] #5 The answer to somebody without the right is written in the command
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in a Cowork session, 2026-12-22 (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt." He answered a table that named this choice: F16 A, only Robert changes status, priority and owner.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The command has a table per intent, by user id; "mark done" never sets Done, for nobody; the maintainer is no longer ignored; the answer to somebody without the right is written down.
<!-- SECTION:FINAL_SUMMARY:END -->

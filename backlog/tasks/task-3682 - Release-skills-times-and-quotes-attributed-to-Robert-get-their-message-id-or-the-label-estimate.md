---
id: TASK-3682
title: >-
  Release skills: times and quotes attributed to Robert get their message id or
  the label estimate
status: To Do
assignee: []
created_date: '2026-12-21T23:25:49Z'
labels:
  - docs
  - release
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: low
ordinal: 3669000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
.claude/rules/discord.md:33 to 39 (Robert, 2026-11-26) wants every time, date or number attributed to Robert or Sergeant D quoted verbatim with the message id, or as "interactive, HH:MM". beta-release-2x still has times of 2026-11-25 that do not agree with git (lines 51 to 52, 94 and 104: 22:50 and 22:20), and later lines with a date and quote without an id: lines 50 to 57, 72 to 73 and 483 to 484. A reader cannot check them.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F24) and chapter 14 (P20). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every time or quote of Robert or Sergeant D in beta-release-2x, release-2x and update-docs-2x has a message id or "interactive, HH:MM", or is labelled "time not verified"
- [ ] #2 The three times of 2026-11-25 are compared with the Discord message or the commit; the right value or the label is in the text
- [ ] #3 No id or time is filled in from memory: the source of each is in the notes
<!-- AC:END -->

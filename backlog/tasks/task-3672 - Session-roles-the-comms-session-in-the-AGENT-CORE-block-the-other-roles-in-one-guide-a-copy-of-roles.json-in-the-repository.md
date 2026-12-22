---
id: TASK-3672
title: >-
  Session roles: the comms session in the AGENT-CORE block, the other roles in
  one guide, a copy of roles.json in the repository
status: Done
assignee: []
created_date: '2026-12-21T23:25:07Z'
updated_date: '2026-12-22T00:02:04Z'
labels:
  - process
  - docs
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: medium
ordinal: 3658000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The AGENT-CORE block knows the maintainer, the coordinator, the developer and the bench-tester. The comms session (BlueFlame) owns fixed steps in beta-release-2x (Phase 6) and in /check_otgw_issues, but no rule file defines it. The definitions are in roles.json on the workstation, ten roles according to docs/process/agentic-setup.md, outside the repository: model, tools and rights cannot be checked by a reader or restored on a second machine. "BlueFlame" also means two things, the bot account and the session.

Robert decides. Options:
A. The comms session in the core block, the other roles in one guide.
B. Leave it. No work; the rights stay spread over a command, a guide and task notes.
C. The comms work goes back to the coordinator. One role less, more writing for the coordinator.

Recommendation: A. agentic-setup.md already describes the ten roles in plain words. Largest risk: a definition that differs from the running sessions, so start by describing what is there.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F9 and F28) and chapter 14 (P5, P23, question 1). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert's choice is quoted in the notes
- [x] #2 With option A: one paragraph in the AGENT-CORE block says what the comms session may read, post and never decide, and that questions to Robert go through the coordinator; the three copies stay equal
- [x] #3 One guide lists each role with owner of, may, may not, and hands over to; /check_otgw_issues and beta-release-2x point to it
- [x] #4 A copy of roles.json without private data (no addresses, ids or tokens) is in the repository, and the guide says which copy leads
- [x] #5 The guide separates the bot account from the session name
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in a Cowork session, 2026-12-22 (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt." He answered a table that named this choice: F28 A, the comms session in the core block, the roles in one guide.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC2: the Roles bullet in the core block, equal in the three files. AC3 to AC5: docs/guides/session-roles.md with owner, may not and hand-over per role, and session-roles.json as a cleaned copy; the workstation file leads; the bot account and the session are told apart.
<!-- SECTION:FINAL_SUMMARY:END -->

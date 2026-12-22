---
id: TASK-3680
title: 'Copilot profile gpt-5-beast-mode: the project instructions win'
status: To Do
assignee: []
created_date: '2026-12-21T23:25:41Z'
labels:
  - docs
  - process
  - agentic
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: low
ordinal: 3667000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
.github/agents/gpt-5-beast-mode.agent.md:12 says that on a conflict "ambitious persistence > safety > correctness > speed" applies, and line 9 says to never yield early. The AGENT-CORE block says that CLAUDE.md wins and that hard stops need Robert's yes. The clean-up plan (decision D4) keeps the generic agent profiles.

Robert decides. Options:
A. Keep the profile and replace the conflict rule by one line: the project instructions win.
B. Delete the profile, against D4.
C. Leave it.

Recommendation: A. One line, and it keeps D4.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F17) and chapter 14 (P15, question 4). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Robert's choice is quoted in the notes
- [ ] #2 With option A: the conflict rule says that .github/copilot-instructions.md and the AGENT-CORE block win over the profile, and that a hard stop is always asked
- [ ] #3 The other profiles in .github/agents/ are searched for a rule of the same kind; the result is in the notes
<!-- AC:END -->

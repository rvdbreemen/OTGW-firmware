---
id: TASK-3678
title: 'Code graph: refresh graphify-out or retire it'
status: To Do
assignee: []
created_date: '2026-12-21T23:25:33Z'
labels:
  - graph
  - agentic
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: low
ordinal: 3665000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
graphify-out/GRAPH_REPORT.md is of 2026-07-26. Since then 1,092 commits touched src/. An agent that looks up a caller or a component in the graph gets the state of five months ago. A new run costs model tokens; the amount was not measured. Commands and skills that send an agent to the graph were not listed for this finding.

Robert decides. Options:
A. Refresh it now and once per stable release.
B. Retire it; the C4 docs and git grep take its place.
C. Leave it, with a line on top that says how old it is.

Recommendation: B, unless the list of users shows that it is used. Something nobody refreshed for five months is probably not missed, but that is an assumption: the list comes first.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F19) and chapter 14 (P10). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The notes list who uses the graph: instructions, skills, commands and hooks that point to it
- [ ] #2 Robert's choice is quoted in the notes
- [ ] #3 With option A: a new graph with its date and commit, and a stated moment for the next one
- [ ] #4 With option B: the directory and every pointer to it are gone, and the plan file (F8 of the clean-up plan, "tracked by design") is corrected
<!-- AC:END -->

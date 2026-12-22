---
id: TASK-3679
title: >-
  Process guides: release-workflow.md, RELEASE_PROCESS.md and
  second-machine-setup.md describe a flow that no longer exists
status: Done
assignee: []
created_date: '2026-12-21T23:25:38Z'
updated_date: '2026-12-22T00:01:16Z'
labels:
  - docs
  - process
  - agentic
milestone: 2.1.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: low
ordinal: 3666000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
docs/process/release-workflow.md:35 describes .github/workflows/release.yml, which does not exist. docs/process/RELEASE_PROCESS.md tells the reader to run python build.py --target all and to merge dev into main (lines 46 to 57), against the build rule and the branch model of 2026-06-20. docs/guides/second-machine-setup.md does not name the supervisor that starts the sessions, nor the files a second machine needs from outside the repository.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F17) and chapter 14 (P10). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 release-workflow.md and RELEASE_PROCESS.md are archived with a pointer to /release, /release-2x and /beta-release-2x, or rewritten to match them; published links to them still resolve
- [x] #2 second-machine-setup.md names the supervisor, the role definitions, the build ledger directory and the private register, each with where it comes from
- [x] #3 git grep finds no other guide that tells the reader to run python build.py directly or to merge dev into main
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: both pages are archived under docs/archive/ with a note on top; a pointer page stays at the old paths, so published links resolve. AC2: second-machine-setup.md names the agent-restart folder, the ledgers, the field data, the private register, the code graph and the stamps. AC3: git grep over docs/guides and docs/process: only the archived text and the bans themselves are left.
<!-- SECTION:FINAL_SUMMARY:END -->

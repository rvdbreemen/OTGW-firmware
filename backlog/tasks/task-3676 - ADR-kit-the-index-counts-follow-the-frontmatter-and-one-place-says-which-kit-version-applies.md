---
id: TASK-3676
title: >-
  ADR kit: the index counts follow the frontmatter, and one place says which kit
  version applies
status: Done
assignee: []
created_date: '2026-12-21T23:25:26Z'
updated_date: '2026-12-22T00:00:24Z'
labels:
  - adr
  - docs
  - agentic
milestone: 2.1.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: low
ordinal: 3663000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
docs/adr/README.md (Summary table, about line 1335) says 276 Accepted and 49 Superseded, plus rows for "Amended" and "Superseded by adr-124". The frontmatter of the ADR files gives 273 Accepted, 52 Superseded and 5 Proposed. scripts/adr_governance.py index-check looks only whether every ADR is listed once, so the difference is not seen. The kit itself exists in four versions: the vendored tools/adr-kit (its own task, F26), bin/adr-judge (v0.12.0+), .claude/adr-kit-guide.md (v0.30.5) and the installed plugin.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F18) and chapter 14 (P10). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The summary in docs/adr/README.md is generated from the frontmatter, or removed with a pointer to the command that counts
- [x] #2 index-check fails when a count or a listed status differs from the frontmatter; a test shows red on the present README
- [x] #3 bin/adr-judge and .claude/adr-kit-guide.md come from one named version, or a note says why they differ and which one leads
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the summary and the rows are the generated index; four ADRs (122, 124, 140, 141) had no last status_history entry, which made the generator show an old status; the entries are added. AC2: index-check compares counts and statuses with the frontmatter; on the old README it reported 6 differences, now 0. AC3: .githooks/README.md says the plugin leads and bin/ is the copy for CI. Not done: bin/adr-judge is not updated to the plugin version.
<!-- SECTION:FINAL_SUMMARY:END -->

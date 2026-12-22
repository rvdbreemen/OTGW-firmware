---
id: TASK-3681
title: >-
  SAT register: entries for the approval of the ADR-307 deviation list and the
  ranking directive of 2026-11-21
status: Done
assignee: []
created_date: '2026-12-21T23:25:45Z'
updated_date: '2026-12-22T00:17:11Z'
labels:
  - sat
  - adr
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: medium
ordinal: 3668000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-307 is Accepted, while its own text says "Register entry: not yet assigned" under the approval of the deviation list (Robert: "Akkoord", DM 1576318201535402077, 2026-11-28). The rule is that a decision is recorded before it is implemented and that every SAT claim cites its entry. The directive of 2026-11-21 that turned the ranking around (our implementation leads, TASK-3013) is in the rule files and the changelog; whether it has a register entry could not be checked, because the register is a private submodule. No decision is needed: both decisions exist, only the record is missing.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F22) and chapter 14 (P19). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The register is searched for both decisions; the entry numbers, or "not found", are in the notes (numbers only, no register text)
- [x] #2 A missing entry is added in the private register with the message id, and the pointer commit follows the rule of .githooks/README.md
- [x] #3 ADR-307 names the entry number instead of "not yet assigned"
- [x] #4 The other Accepted ADRs are searched for "not yet assigned" or an equal phrase; the result is in the notes
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the approval of the ADR-307 deviation list is entry 545 (the DM id is in it); the ranking directive of 2026-11-21 was not in the register. AC2: entry 692 added on 2026-12-22; it says that no verbatim quote and no message id were kept. The index tool reports 692 entries, index current; the pointer moves from b804e41 to 00d1849. AC3: ADR-307 names 545; the open question in ADR-292 is closed. AC4: a search over docs/adr for "not yet assigned" and four equal phrases found only ADR-307.
<!-- SECTION:FINAL_SUMMARY:END -->

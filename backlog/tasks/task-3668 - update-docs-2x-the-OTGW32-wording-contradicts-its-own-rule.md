---
id: TASK-3668
title: 'update-docs-2x: the OTGW32 wording contradicts its own rule'
status: Done
assignee: []
created_date: '2026-12-21T23:24:55Z'
updated_date: '2026-12-22T00:01:54Z'
labels:
  - docs
  - release
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: low
ordinal: 3654000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
.claude/skills/update-docs-2x/SKILL.md:41 says that the OpenTherm Gateway OTGW32 may be named in the README, manuals and release notes (Robert, 2026-11-27). Line 148 tells the writer not to add OTGW32 mentions, lines 213 and 239 say "no OTGW32", and the check on line 219 greps the release notes for OTGW32 as an error. An agent that follows the later lines removes text that is allowed, or reports a false finding. No decision is needed: the rule of 2026-11-27 stands in the AGENT-CORE block.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F25) and chapter 14 (P21). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Lines 148, 213, 219 and 239 follow the rule on line 41; the check no longer reports OTGW32
- [x] #2 The limits stay: no sales date, price or shop that Robert has not given
- [x] #3 The other release skills are searched for the same leftover and the result is in the notes
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Lines 148, 213, 219 and 239 follow the rule of line 41; also the control character in "described as off by default" and the broken path of build.bat in beta-release-2x are repaired. The other release skills carry no ban on the name.
<!-- SECTION:FINAL_SUMMARY:END -->

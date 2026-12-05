---
id: TASK-3097
title: >-
  AGENT-CORE: DM is the default channel for questions to Robert (interactive
  answers per batch only)
status: Done
assignee: []
created_date: '2026-11-26T06:06:00Z'
updated_date: '2026-12-05T07:40:00Z'
labels:
  - docs
dependencies: []
ordinal: 1162000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Docs-only. One line under Roles in the AGENT-CORE block, identical in CLAUDE.md, AGENTS.md and copilot-instructions.md (Robert DM 1575391661528449066, wording from DM 1575391175307694113).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The line is identical in the three files and tests/test_agent_core_block.py is green
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the line 'DM default.' is in CLAUDE.md:19, AGENTS.md:14 and .github/copilot-instructions.md:10; python tests/test_agent_core_block.py on 2026-12-05: Ran 6 tests, OK.
<!-- SECTION:FINAL_SUMMARY:END -->

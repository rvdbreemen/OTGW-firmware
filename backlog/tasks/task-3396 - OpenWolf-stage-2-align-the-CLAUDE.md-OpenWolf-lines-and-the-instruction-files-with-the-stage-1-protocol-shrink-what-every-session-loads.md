---
id: TASK-3396
title: >-
  OpenWolf stage 2: align the CLAUDE.md OpenWolf lines and the instruction files
  with the stage 1 protocol, shrink what every session loads
status: To Do
assignee: []
created_date: '2026-12-10T22:53:48Z'
updated_date: '2026-12-22T12:02:47Z'
labels:
  - process
  - docs
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1328000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3391 (stage 1 changed .wolf/OPENWOLF.md and .claude/rules/openwolf.md: anatomy.md and memory.md are maintained by the hooks, cerebrum.md is read on demand, the Do-Not-Repeat read points at .wolf/do-not-repeat.md). CLAUDE.md lines 1-5 still say 'Check .wolf/cerebrum.md before generating code. Check .wolf/anatomy.md before reading files.' and so contradict it. Stage 2 edits CLAUDE.md (the OpenWolf head and any other instruction diet item the coordinator lists), with the tests that pin it (tests/test_claude_md_core.py, tests/test_agent_core_block.py, tests/test_adr_governance.py) updated in the SAME commit, and keeps AGENT-CORE word for word identical in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md unless the change is made in all three at once. Needs the coordinator's final list from his 2026-12-10 audit before any edit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 CLAUDE.md OpenWolf head no longer contradicts .wolf/OPENWOLF.md; before/after quotes in the notes
- [ ] #2 The pinned tests (test_claude_md_core, test_agent_core_block, test_adr_governance) updated in the same commit and passing, counts quoted
- [ ] #3 AGENT-CORE block identical in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md after the change
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

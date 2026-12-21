---
id: TASK-3657
title: >-
  Process docs: implement-next-task and the bench-request texts carry the
  decided values (6 jobs, SAT 24 hour rule, bench request direct)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T23:21:12Z'
updated_date: '2026-12-21T23:21:19Z'
labels:
  - docs
  - process
  - agentic
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3643000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Finding F33. Three decisions had an old value in the text a development session follows: at most 4 compiler jobs (6 since 2026-12-19, TASK-3590), waiting for Sergeant D without a limit (24 hour rule since 2026-12-17, entry 678), and a bench request through the coordinator (straight to the bench-tester since 2026-12-16, TASK-3464). Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13. Robert approved the six improvements in the Cowork session, 2026-12-22: "Ik ben akkoord, voer ze uit".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 implement-next-task names 6 jobs, the 24 hour rule with SD-AUTO ids, and the direct bench request with a copy to the coordinator
- [x] #2 The AGENT-CORE block, CLAUDE.md, agent-build-and-bench.md and bench-check.md describe the same bench-request route; tests/test_agent_core_block.py passes
- [x] #3 No text in the instruction files still sends a bench request through the coordinator
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: SKILL.md changed on the three points. AC2: tests/test_agent_core_block.py OK, the block is word for word the same in the three files. AC3: git grep for a bench run or request through the coordinator finds no instruction text. Text only, no firmware change. The coordinator still gives the push slot; that rule did not change.
<!-- SECTION:FINAL_SUMMARY:END -->

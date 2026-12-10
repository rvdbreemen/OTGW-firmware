---
id: TASK-3391
title: >-
  Process: OpenWolf stage 1, split live Do-Not-Repeat out of cerebrum.md and
  drop the memory.md append, the anatomy update duty and the mandatory anatomy
  and cerebrum reads
status: To Do
assignee: []
created_date: '2026-12-10T22:06:19Z'
labels:
  - docs
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1323000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Docs and instruction files only. From the 2026-12-10 optimisation audit (plan items C6 and the token sinks). Robert, interactive 23:00 (relayed by the coordinator), chose 'A: gefaseerd, eerst OpenWolf'. Today .wolf/OPENWOLF.md mandates reading cerebrum.md (49.5 KB) and anatomy.md (45.9 KB per the audit) every session and appending to memory.md (6.5 MB, write-only per the audit): about 23k tokens per session if obeyed (audit estimate, bytes/4). Stage 1 keeps what is useful (the live Do-Not-Repeat entries, 10 to 20 per the audit) in one small file and drops the three duties. Stage 2 (CLAUDE.md shrink to about 18 KB, with test_claude_md_core.py and test_adr_governance.py updated in the same commit) is a SEPARATE later task. AGENT-CORE and the binding-ADR list are not touched.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The live Do-Not-Repeat entries of .wolf/cerebrum.md (section at line 103, 49.5 KB file) are moved into one small file (name set in the plan, dates kept) and cerebrum.md keeps its other sections; entry counts before and after are quoted so none is lost
- [ ] #2 .wolf/OPENWOLF.md and .claude/rules/openwolf.md no longer require the memory.md append, the anatomy update duty or the mandatory anatomy.md and cerebrum.md reads; the Do-Not-Repeat read stays and points at the new small file; evidence: git diff of both files
- [ ] #3 CLAUDE.md, AGENTS.md and .github/copilot-instructions.md are not changed, so AGENT-CORE and the binding-ADR list are untouched; tests/test_claude_md_core.py, tests/test_agent_core_block.py and tests/test_adr_governance.py pass, counts quoted
- [ ] #4 Every other reader or writer of memory.md, anatomy.md and cerebrum.md is listed (repo grep over tests, scripts, .githooks and .claude, plus the installed OpenWolf hooks) and each is updated or left with a stated reason; the lines in CLAUDE.md that still say 'check cerebrum.md and anatomy.md' contradict the new OPENWOLF.md until stage 2 and are named in the task notes
- [ ] #5 The CLAUDE.md stage 2 task exists (separate, later, with its test updates in the same commit) and is linked from the notes
<!-- AC:END -->

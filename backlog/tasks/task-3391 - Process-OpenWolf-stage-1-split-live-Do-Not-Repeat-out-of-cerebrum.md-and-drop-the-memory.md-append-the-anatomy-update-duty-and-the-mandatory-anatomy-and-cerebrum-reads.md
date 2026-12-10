---
id: TASK-3391
title: >-
  Process: OpenWolf stage 1, split live Do-Not-Repeat out of cerebrum.md and
  drop the memory.md append, the anatomy update duty and the mandatory anatomy
  and cerebrum reads
status: To Do
assignee: []
created_date: '2026-12-10T22:06:19Z'
updated_date: '2026-12-10T22:34:18Z'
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

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-10 (otgw-docs). HELD: write-only plan text; no file change and no push until the coordinator sends the final list (his audit of 23:2x changes the scope). Docs and instruction files only; CLAUDE.md, AGENTS.md and .github/copilot-instructions.md stay untouched (stage 2 is a separate later task).
Facts opened at origin/dev ef2a6edd0: .wolf/cerebrum.md is 49.5 KB (about 95 list entries, Do-Not-Repeat section from line 103, Decision Log from line 178); .wolf/OPENWOLF.md 6.7 KB and .claude/rules/openwolf.md 1.3 KB both mandate the memory.md append, anatomy.md checks and cerebrum.md reads; CLAUDE.md line 1-5 still says 'check cerebrum.md and anatomy.md' (contradiction until stage 2); .claude/settings.json runs .wolf/hooks (session-start, pre-read, post-read, pre-write, post-write, stop).
1. Wait for the coordinator's final list; record it in the notes verbatim and re-scope this plan against it.
2. Count entries in cerebrum.md Do-Not-Repeat (before). Move the live entries, dates kept, into one small file (name fixed in the notes, for example .wolf/do-not-repeat.md); cerebrum.md keeps its other sections; count after, quote both counts.
3. Edit .wolf/OPENWOLF.md and .claude/rules/openwolf.md: drop the memory.md append, the anatomy.md update duty and the mandatory anatomy/cerebrum reads; keep a Do-Not-Repeat read pointing at the new file.
4. List every other reader or writer of memory.md, anatomy.md and cerebrum.md: repo grep over tests, scripts, .githooks, .claude and the installed .wolf/hooks. Each is updated or left with a stated reason in the notes.
5. Run tests/test_claude_md_core.py, tests/test_agent_core_block.py and tests/test_adr_governance.py through python scripts/run_tests.py (each file alone), counts quoted; run only when commit charge is below the 82 % limit.
6. Create the CLAUDE.md stage 2 task (separate, later, test updates in the same commit) and link it in the notes.
Risk: the installed hooks may rewrite the files or append to memory.md regardless of the text change; step 4 must read the hook scripts before step 3 is committed.
<!-- SECTION:PLAN:END -->

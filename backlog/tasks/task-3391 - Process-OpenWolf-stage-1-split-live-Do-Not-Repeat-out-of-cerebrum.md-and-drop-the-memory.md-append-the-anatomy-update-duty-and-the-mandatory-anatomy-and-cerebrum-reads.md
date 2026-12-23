---
id: TASK-3391
title: >-
  Process: OpenWolf stage 1, split live Do-Not-Repeat out of cerebrum.md and
  drop the memory.md append, the anatomy update duty and the mandatory anatomy
  and cerebrum reads
status: Done
assignee: []
created_date: '2026-12-10T22:06:19Z'
updated_date: '2026-12-23T07:55:09Z'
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
- [x] #1 The live Do-Not-Repeat entries of .wolf/cerebrum.md (section at line 103, 49.5 KB file) are moved into one small file (name set in the plan, dates kept) and cerebrum.md keeps its other sections; entry counts before and after are quoted so none is lost
- [x] #2 .wolf/OPENWOLF.md and .claude/rules/openwolf.md no longer require the memory.md append, the anatomy update duty or the mandatory anatomy.md and cerebrum.md reads; the Do-Not-Repeat read stays and points at the new small file; evidence: git diff of both files
- [x] #3 AGENT-CORE block unchanged; CLAUDE.md and AGENTS.md changed only for the ADR-101 and ADR-177 gate wording (not .github/copilot-instructions.md); tests/test_claude_md_core.py, tests/test_agent_core_block.py and tests/test_adr_governance.py pass, counts quoted
- [x] #4 Every other reader or writer of memory.md, anatomy.md and cerebrum.md is listed (repo grep over tests, scripts, .githooks and .claude, plus the installed OpenWolf hooks) and each is updated or left with a stated reason; the lines in CLAUDE.md that still say 'check cerebrum.md and anatomy.md' contradict the new OPENWOLF.md until stage 2 and are named in the task notes
- [x] #5 The CLAUDE.md stage 2 task exists (separate, later, with its test updates in the same commit) and is linked from the notes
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Hold released 2026-12-10 23:4x by the coordinator (Robert 23:37: 'Voer de verbeteringen uit die jij goed vind, ga ervoor'). Stage 1 executed in one docs commit with instruction-diet step 1 items (a) backlog-mcp-guard message now names the backlog CLI, (b) parent D:/Users/Robert/Documents/GitHub/CLAUDE.md graphify line says 'in OTGW-firmware use graphify update src' (file is outside any git repo: edited directly, before/after quoted in the report), (c) the ADR-101 and ADR-177 lines of the binding-ADR list in CLAUDE.md and AGENTS.md say what is really gated (the declared gate, and that the pre-commit adr-judge hook is off by default since 2026-05-31, .githooks/pre-commit:84-88); the AGENT-CORE block itself is untouched.

Verified in this session that the hooks do the work (file:line, repo at origin/dev 9c9094b11): .claude/settings.json registers SessionStart, PostToolUse (Write|Edit, Read, Write|Edit|MultiEdit), Stop and PreToolUse hooks for .wolf/hooks/*.js; .wolf/hooks/post-write.js:41-95 updates anatomy.md (atomic tmp+rename) and :105-118 appends to memory.md; .wolf/hooks/session-start.js:37-38 appends a session header to memory.md; .wolf/hooks/stop.js:97-102 writes a session summary line to memory.md. Limit: post-write fires on Write|Edit|MultiEdit only, so an edit made through Bash is not tracked in anatomy.md.

Do-Not-Repeat split: 72 entry lines before in .wolf/cerebrum.md (21213 bytes section), 72 entry lines after in the new .wolf/do-not-repeat.md, identical line by line (python compare against git show HEAD:.wolf/cerebrum.md); the other three sections of cerebrum.md are byte-identical; cerebrum.md went from 49290 to 28187 bytes and keeps a '## Do-Not-Repeat' heading with a pointer line. FINDING for the coordinator: .wolf/hooks/pre-write.js:36-62 (checkCerebrum) reads the '## Do-Not-Repeat' section of cerebrum.md and writes a stderr warning (non-blocking, substring match on quoted words) when an edit contains one of the entry patterns; with the section moved it finds no entries and returns silently (:39-40), so that advisory warning is dormant. The hook was not changed (installed OpenWolf code, not in scope of the order); decision open: point checkCerebrum at .wolf/do-not-repeat.md (about 2 lines) or accept the dormant warning.

Other readers and writers of cerebrum.md, anatomy.md, memory.md (grep over tests, scripts, .githooks, .claude, .wolf/hooks): .claude/rules/openwolf.md and .wolf/OPENWOLF.md (both updated); .claude/skills/implement-next-task/SKILL.md:241 says new learnings go in .wolf/cerebrum.md (still true, left); scripts/run_tests.py matches '.wolf' only as a path (no change); hooks session-start.js:41-56 and stop.js:129-143 only nag when cerebrum.md was not updated (left, advisory); no test reads these files. Still contradicting until stage 2: CLAUDE.md lines 1-5 ('Check .wolf/cerebrum.md before generating code. Check .wolf/anatomy.md before reading files.'). Stage 2 task created (see its id in the report).

Tests (one call, python scripts/run_tests.py test_adr_governance test_agent_core_block test_claude_md_core -j 1, commit charge 73.1 % before): test_adr_governance 17 tests PASS, test_agent_core_block 6 PASS, test_claude_md_core 5 PASS. Guard hook: the message was run before and after with a task-file Edit payload (exit 2 both times, text changed from the MCP list to the backlog CLI list; a src file payload exits 0). NOT run: red-on-old for the ADR-list rewording (the pinned test compares CLAUDE.md with AGENTS.md word for word, so a one-sided change would be red; both were changed identically), full tests folder, evaluate.py.

AC3 as written ('CLAUDE.md, AGENTS.md and .github/copilot-instructions.md are not changed') no longer holds: the coordinator's item (c) changed the ADR-101 and ADR-177 lines in CLAUDE.md and AGENTS.md (outside AGENT-CORE). AC3 stays unticked until the coordinator rewords it or accepts the deviation; AGENT-CORE and the binding-ADR id list are unchanged.

2026-12-11 00:0x coordinator decisions: (i) .wolf/hooks/pre-write.js now reads .wolf/do-not-repeat.md (one line, +1/-1): payload with the word 'backlog' (a quoted word of a Do-Not-Repeat entry) gives no warning on the HEAD hook and the 'OpenWolf cerebrum warning' on the edited hook (exit 0 both; stderr read with utf-8). (ii) AC3 reworded by the coordinator's decision: AGENT-CORE block unchanged; CLAUDE.md/AGENTS.md changed only for the ADR-101/177 gate wording; evidence is the diff of f5bdafa06 (4 lines in each of the two files) and the three pinned test files passing (17, 6, 5 tests). (iii) Stage 2 stays HELD as TASK-3396 (low); no further tasks.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: 72 Do-Not-Repeat entries moved to .wolf/do-not-repeat.md, identical line by line. AC2: the mandatory reads and append duties are gone from .wolf/OPENWOLF.md and .claude/rules/openwolf.md. AC3: AGENT-CORE unchanged, the three pinned tests passed (17, 6, 5) and pass in the 2026-12-23 sweep. AC4: the readers and writers are listed in the notes, each changed or left with a reason; .wolf/hooks/pre-write.js now reads the new file; the CLAUDE.md lines are named. AC5: stage 2 is TASK-3396.
Not verified: a red run for the changed ADR-list wording.
Follow-up: TASK-3396.
<!-- SECTION:FINAL_SUMMARY:END -->

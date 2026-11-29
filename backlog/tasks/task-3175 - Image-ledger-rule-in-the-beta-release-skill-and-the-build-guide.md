---
id: TASK-3175
title: Skills and workflows use the build ledger as the single truth
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-11-29T08:50:00Z'
updated_date: '2026-11-29T09:22:00Z'
labels:
  - process
  - docs
milestone: 2.0.0
dependencies: []
ordinal: 1210000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-29 (CLI 09:48 and 09:52): per BUILD one ledger, OTGW-field-data/_builds/<build>.md, is the single truth (not per image: his dictation said beeld, he meant build). Adapt skills, workflows and build scripts to use it; after publication a build ledger is kept 7 days, then archived. This task is the docs part (skills, guides, retention line); scripts/buildledger.py (open, add, check --for publish, archive --days 7) is poc-dev's. Rule text: 'a fact that is not in the ledger is not evidence'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 beta-release-2x, release-2x and implement-next-task skills, the 1.x redirect skills and docs/guides/agent-build-and-bench.md (section 'The build ledger') say: open the ledger, every phase appends a line, buildledger.py check --for publish before tag and publish, a fact not in the ledger is not evidence, a different binary than the soaked one needs its own soak line or a waiver line with Robert's words
- [x] #2 Retention line for the nightly cleanup written: archive --days 7 after the cleanup; ledger kept 7 days after the PUBLISHED line
- [x] #3 Docs tests green (test_docs_no_em_dash)
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Pushed 2026-11-29 10:11 as 5dfa99c05 (ff af5b111a2..5dfa99c05, fresh fetch showed 5dfa99c05); AGENT-CORE bullet pushed by the coordinator as af5b111a2 (Robert's approval was given in the coordinator session; this task did not touch CLAUDE.md, AGENTS.md or copilot-instructions). AC1: the build-ledger rule is in .claude/skills/beta-release-2x/SKILL.md (Phase 0 open and link, every phase appends, Phase 3 evidence = ledger lines, Phase 4 and 5 check --for publish, PUBLISHED line, Phase 6 posts, Phase 7 retention), release-2x, implement-next-task (Step 5 and 9), the 1.x redirect skills beta-prerelease and release, and docs/guides/agent-build-and-bench.md section 'The build ledger' (line content, who appends, the nine types, tool, retention 7 days). AC2: the nightly-cleanup line 'python scripts/buildledger.py archive --days 7 after the cleanup' was written and sent to the coordinator for his cron file; the guide states the 7 day retention. AC3: python -m pytest tests/test_docs_no_em_dash.py 2 passed, test_agent_core_block 6 passed, test_manual_generated 4 passed, evaluate --quick 90 passed 0 failed. Not verified: scripts/buildledger.py is poc-dev's and was not run by this task; the skills point to it. .claude/workflows has no build or soak workflow to change.
<!-- SECTION:FINAL_SUMMARY:END -->

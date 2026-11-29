---
id: TASK-3175
title: Skills and workflows use the build ledger as the single truth
status: To Do
assignee:
  - '@otgw-docs'
created_date: '2026-11-29T08:50:00Z'
updated_date: '2026-11-29T08:54:00Z'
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
- [ ] #1 beta-release-2x, release-2x and implement-next-task skills, the 1.x redirect skills and docs/guides/agent-build-and-bench.md (section 'The build ledger') say: open the ledger, every phase appends a line, buildledger.py check --for publish before tag and publish, a fact not in the ledger is not evidence, a different binary than the soaked one needs its own soak line or a waiver line with Robert's words
- [ ] #2 Retention line for the nightly cleanup written: archive --days 7 after the cleanup; ledger kept 7 days after the PUBLISHED line
- [ ] #3 Docs tests green (test_docs_no_em_dash)
<!-- AC:END -->

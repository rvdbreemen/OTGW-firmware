---
id: TASK-3172
title: Second read of the committed diff before a candidate build
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-11-29T06:26:00Z'
updated_date: '2026-12-05T07:40:00Z'
labels:
  - process
  - docs
milestone: 2.0.0
dependencies: []
ordinal: 1208000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert adopted (DM, 2026-11-29 07:27 via the coordinator) the rule: a firmware candidate that goes to the bench gets a second read of the committed diff before the build slot is requested. Documented in docs/guides/agent-build-and-bench.md, build section.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/guides/agent-build-and-bench.md carries the rule text in the build-slot section
- [x] #2 docs tests pass
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: docs/guides/agent-build-and-bench.md:11 (second read before the build slot, TASK-3172) and :13 (checklist) carry the rule text. AC2: docs tests run 2026-12-05: tests/test_docs_no_em_dash.py OK, tests/test_manual_generated.py 4 OK, tests/test_manual_sat_commands.py 6 OK; the full docs suite was not run on this laptop (NAS only).
<!-- SECTION:FINAL_SUMMARY:END -->

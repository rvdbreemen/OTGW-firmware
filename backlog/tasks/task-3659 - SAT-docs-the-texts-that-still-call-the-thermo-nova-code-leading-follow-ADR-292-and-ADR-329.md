---
id: TASK-3659
title: >-
  SAT docs: the texts that still call the thermo-nova code leading follow
  ADR-292 and ADR-329
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T23:21:54Z'
updated_date: '2026-12-21T23:22:02Z'
labels:
  - docs
  - sat
  - agentic
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3645000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Finding F21. firmware-sat-spec.md (itself rank 2) called the thermo-nova code leading, thermo-nova-spec.md carried "ground truth" in its title, and /backlog_discord asked for a comparison with thermo-nova. Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13. Robert approved the six improvements in the Cowork session, 2026-12-22: "Ik ben akkoord, voer ze uit".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 firmware-sat-spec.md states its own rank and that the recorded decisions and newer code win over it
- [x] #2 thermo-nova-spec.md is marked historical at the top
- [x] #3 /backlog_discord asks for a comparison with our firmware and, where relevant, the latest 5.x release
- [x] #4 tests/test_sat_ground_truth_block.py passes
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 to AC3: the three texts changed; the body of the two specs is not rewritten, a note at the top says how to read older sentences. AC4: OK (2 skipped, the private register is not in this checkout). No SAT behaviour changed.
<!-- SECTION:FINAL_SUMMARY:END -->

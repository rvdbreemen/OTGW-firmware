---
id: TASK-3290
title: >-
  run_tests never runs the --old-rev proofs of host harnesses
  (local_frame_consumers, boiler_unsupported_origin)
status: To Do
assignee: []
created_date: '2026-12-06T16:44:00Z'
updated_date: '2026-12-22T12:00:11Z'
labels:
  - tests
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1265000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3289 found test_local_frame_consumers --old-rev had drifted (mutant lists and OLD baseline) for weeks while the default run_tests pass stayed green after 21fbb8544 was fixed. Gap: no scheduled or CI run of the --old-rev/mutant mode. Idea only, no code: a nightly or per-push job on the NAS.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

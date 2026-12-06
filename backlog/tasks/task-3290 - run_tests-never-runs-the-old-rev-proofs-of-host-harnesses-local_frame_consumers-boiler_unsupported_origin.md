---
id: TASK-3290
title: >-
  run_tests never runs the --old-rev proofs of host harnesses
  (local_frame_consumers, boiler_unsupported_origin)
status: To Do
assignee: []
created_date: '2026-12-06T16:44:00Z'
labels:
  - tests
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1265000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3289 found test_local_frame_consumers --old-rev had drifted (mutant lists and OLD baseline) for weeks while the default run_tests pass stayed green after 21fbb8544 was fixed. Gap: no scheduled or CI run of the --old-rev/mutant mode. Idea only, no code: a nightly or per-push job on the NAS.
<!-- SECTION:DESCRIPTION:END -->

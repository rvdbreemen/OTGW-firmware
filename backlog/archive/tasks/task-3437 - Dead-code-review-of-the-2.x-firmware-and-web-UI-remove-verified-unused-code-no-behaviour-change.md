---
id: TASK-3437
title: >-
  Dead code review of the 2.x firmware and web UI: remove verified unused code,
  no behaviour change
status: In Progress
assignee:
  - '@myself'
created_date: '2026-12-12T18:22:44Z'
updated_date: '2026-12-14T21:28:39Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1367000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-12 19:20 (typed): 'Do a deadcode review and fix that'. Scope: src/OTGW-firmware C/C++ sources and headers and the v2 web UI (JS, CSS, HTML ids, i18n keys) at origin/dev 4b722b3ba; excludes src/libraries, vendored web libraries, generated files, safeboot, and symbols already removed on lane/sat-ctl by TASK-3148. Method: finders per area with grep evidence, an independent verifier tries to refute each finding, fixers remove only confirmed zero-reference code on local lanes, a reviewer checks every diff. Platform-conditional branches and anything under a binding ADR are reported, not removed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every removed symbol or block has recorded evidence of zero references (all spellings, macros, string keys, tests) and a second reader could not refute it
- [ ] #2 Host tests: run_tests.py green on the changed areas and python evaluate.py --quick shows no new FAIL, with counts in the Final Summary
- [ ] #3 esp32-combo build green and the binary size change before and after is reported
- [ ] #4 Bench-tester flashes the build and confirms boot, health and the SAT/MQTT/REST smoke checks unchanged (no behaviour change)
- [ ] #5 Findings that were not removed (high risk, platform branches, ADR-bound) are listed with the reason in the Final Summary
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Map each component lane to its symbols, task and changed files; keep lane/deadcode as the sole integration lane. 2. Complete an independent second-reader review of every proposed deletion; leave high-risk, platform-conditional and binding-ADR code untouched. 3. Reconcile all eight deletion patches and update the task evidence through the Backlog CLI. 4. Run focused host tests and python evaluate.py --quick. 5. Build esp32-combo once under the machine-wide lock, then request the bench-tester smoke run. 6. Land only after the required evidence; remove redundant lanes/worktrees only after their unique changes are preserved.
<!-- SECTION:PLAN:END -->

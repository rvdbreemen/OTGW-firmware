---
id: TASK-3582
title: >-
  feat-2.0.0: port TASK-3577 (1.x): clean orphan discovery configs of OT IDs
  never seen on the bus
status: To Do
assignee: []
created_date: '2026-12-19T09:17:09Z'
updated_date: '2026-12-19T15:34:40Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1475000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Applies to dev: the daily heal (until the #711 port) and older builds left retained configs for unseen IDs. Port the drip-paced cleanup (auto once after boot when the bus map is loaded, marker file, POST /api/v2/discovery/cleanup, cleanup object in GET /api/v2/discovery) reusing the dev per-ID clear pattern of TASK-648/TASK-1201. Depends on the #711 port. Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Unseen real OT IDs get zero-byte retained configs, one ID per drip tick, never IDs that carried a value; runs once automatically and on demand.
- [ ] #2 Host test of the candidate selection and engine; OpenAPI and docs/api updated.
- [ ] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

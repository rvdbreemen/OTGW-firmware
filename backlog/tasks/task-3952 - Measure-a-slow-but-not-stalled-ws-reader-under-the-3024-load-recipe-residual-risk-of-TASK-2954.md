---
id: TASK-3952
title: >-
  Measure a slow-but-not-stalled /ws reader under the 3024 load recipe (residual
  risk of TASK-2954)
status: To Do
assignee: []
created_date: '2026-12-30 12:33'
updated_date: '2026-12-30T12:34:00Z'
labels:
  - bug
  - websocket
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Residual risk of TASK-2954 (closed on the 2026-12-24 measurement, option A of Robert, DM 1587806423289700473). The TASK-2954 measurement used one slow /ws reader on an OTGW32 without PSRAM (2.0.0-beta.855+3ede088; lowest free heap 65252/55564/55196 B, limit 10240 B). A reader that keeps reading slowly instead of stopping is not measured, and TASK-3024 only covers a stalled reader with an open page and REST polling. Measure that case under the TASK-3024 load recipe.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A slow-but-not-stalled /ws reader under the TASK-3024 load recipe is measured on an OTGW32 without PSRAM: lowest free heap and largest block, with and without the page and REST polling.
- [ ] #2 Result recorded in OTGW-field-data and a ledger row; if the floor of 10240 B is crossed, a new task for a fix is opened.
<!-- AC:END -->

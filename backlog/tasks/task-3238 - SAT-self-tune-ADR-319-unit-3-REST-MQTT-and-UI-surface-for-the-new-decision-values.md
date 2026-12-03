---
id: TASK-3238
title: >-
  SAT self-tune ADR-319 unit 3: REST, MQTT and UI surface for the new decision
  values
status: To Do
assignee: []
created_date: '2026-12-03T22:23:06Z'
labels:
  - sat
  - self-tune
  - adr-319
milestone: 2.0.0
dependencies:
  - TASK-3237
ordinal: 1236000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-319 unit 3 of 4, milestone 2.0.0. Decide and implement which of the new decision values (E, the per-part medians, the step, the reason) are exposed next to the existing self-tune values, through the existing flat MQTT topics (ADR-101) and REST fields. No new setting (ADR-319). If nothing beyond the log line is needed, close with that finding and the reason.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The existing self-tune REST and MQTT fields are listed with file:line, and per new value: exposed or not, with the reason
- [ ] #2 Any new field has a host or web UI test; the reasons few_parts, parts_disagree and no_clock_legacy appear wherever reasons are shown today
<!-- AC:END -->

---
id: TASK-3256
title: SAT static echo pass must not drop a pending run-time publish retry
status: To Do
assignee: []
created_date: '2026-12-04T15:40:00Z'
labels:
  - sat
  - mqtt
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1245000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3129, found by otgw-docs in the second read of 40d4e50d8. satPublishMQTT() clears _sat_publishRetryPending at its start and the static-only pass sets it false at the end. If a full pass left a retry pending (outbox full) and SAT then drops to bActive=false together with an echo rearm or epoch change, the static pass drops that retry and the skipped run-time shadows stay unpublished until SAT is active again. Low impact. Fix: keep the old pending flag across a static-only pass (save and restore).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test reproduces the lost retry on the TASK-3129 code (red)
- [ ] #2 The fix keeps the run-time retry across a static-only pass; the same test is green and the neighbour SAT MQTT tests stay green
<!-- AC:END -->

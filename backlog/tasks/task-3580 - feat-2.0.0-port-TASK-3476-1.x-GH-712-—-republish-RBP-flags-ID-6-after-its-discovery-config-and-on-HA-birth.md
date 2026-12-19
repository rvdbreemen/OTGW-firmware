---
id: TASK-3580
title: >-
  feat-2.0.0: port TASK-3476 (1.x, GH #712) — republish RBP flags (ID 6) after
  its discovery config and on HA birth
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T09:17:03Z'
updated_date: '2026-12-19T09:21:20Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1473000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GH #712 applies to dev: publishRBPFlagsState() is gated per bit and ID 6 is usually read only at boot, so its state goes out before the JIT discovery config and requestMQTTRepublishAll() on HA online waits for a new ID 6 frame that never comes. Port scheduleRBPFlagsRepublish()/serviceRBPFlagsRepublish(). Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 RBP flag states are republished a few seconds after the ID 6 discovery config is published and after an HA online transition, from the stored value.
- [ ] #2 Host test: fails on origin/dev, passes on the fix.
- [ ] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

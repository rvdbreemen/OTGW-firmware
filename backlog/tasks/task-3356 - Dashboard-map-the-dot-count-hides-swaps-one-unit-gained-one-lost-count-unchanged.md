---
id: TASK-3356
title: >-
  Dashboard map: the dot count hides swaps (one unit gained, one lost, count
  unchanged)
status: To Do
assignee: []
created_date: '2026-12-10T06:31:57Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1261000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Review finding of the 0.9.0 plan: in the rehearsal a settings-only unit gained a dot while an opt-out unit lost it and the count stayed 2. The plan compares id lists by hand (snap.py map_dot_uids, explain_loc.py). Follow-up: let the aggregate keep the reason counts (dots hidden by opt-out, by 0,0, gained from settings), so the check does not need ids and the owner of the dashboard can see why a dot is missing.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Aggregate carries counts per reason (opt-out, 0,0, from settings), red test first
- [ ] #2 No coordinates and no unit ids in the new fields
<!-- AC:END -->

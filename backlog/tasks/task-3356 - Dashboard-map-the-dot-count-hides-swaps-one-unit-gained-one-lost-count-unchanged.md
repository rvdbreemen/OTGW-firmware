---
id: TASK-3356
title: >-
  Dashboard map: the dot count hides swaps (one unit gained, one lost, count
  unchanged)
status: Done
assignee: []
created_date: '2026-12-10T06:31:57Z'
updated_date: '2026-12-14T21:16:25Z'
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
- [x] #1 Aggregate carries counts per reason (opt-out, 0,0, from settings), red test first
- [x] #2 No coordinates and no unit ids in the new fields
<!-- AC:END -->

## Closure

Done 2026-12-14 in dashboard master `a1b399b`: the aggregate carries `map_counts` {dots, hidden_optout, hidden_zero, from_device} (no ids, no coordinates), `/api/overview` exposes it and the home map panel shows it; `stats.map_placement` classifies events/device/opt-out/0,0/none. Red/green: `tests/test_map_counts.py`, the browser test in `test_frontend_map.py`; mutants `map-counts-*` RED, the TASK-3343 location mutants updated.

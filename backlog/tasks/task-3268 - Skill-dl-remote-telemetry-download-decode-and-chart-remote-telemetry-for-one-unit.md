---
id: TASK-3268
title: >-
  Skill dl-remote-telemetry: download, decode and chart remote telemetry for one
  unit
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-04T21:33:00Z'
updated_date: '2026-12-04T22:14:00Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 1249000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Project skill that pulls a time window of remote telemetry for one telemetry id, stores raw + decoded + charts under OTGW-field-data/remote-telemetry, reusing the dashboard decoder and analyze-capture plotting.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Skill refuses invalid ids and never writes outside OTGW-field-data (unit tests)
- [x] #2 Live smoke test on one unit with a 15 minute window produces raw, decoded and chart files
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Built .claude/skills/dl-remote-telemetry (SKILL.md + scripts/dl_telemetry.py) and tests/test_dl_remote_telemetry.py: 15 tests green (python -I tests/test_dl_remote_telemetry.py), including an end-to-end run against a local mock PocketBase serving synthetic dashboard-fixture records (15 records, 120 frames, 15 ticks, 1 seq gap, 3 PNGs, GET only, token not in any output). AC2 NOT met: live smoke on the NAS impossible, dashboard has no units and no PocketBase credential is available; the script refuses cleanly (nothing written). Open source check: trivial glue; decoder reused from OTGW-dashboard, plotting stack matplotlib as in analyze-capture.

AC2 live smoke, 2026-12-04 23:13 (laptop clock), a bench unit (fw beta.545), tier A (dashboard, no PocketBase token available): window 2026-12-04T20:45Z-21:00Z (15 min) rc=0, raw/ decoded/ charts/ (3 PNG) + summary.md + SHA256SUMS written under OTGW-field-data/remote-telemetry/. A 15 min window ending 'now' (22:11Z) was refused cleanly, nothing written: the dashboard had no data for it (the unit has no boiler, data only from my SAT-simulation windows). 24 h window: rc=0, 5 non-null room points only. Fix made while smoking: the dashboard decodes a 24 h series server side in ~75 s, so dash_get timeout raised 60 s -> 300 s. Unit tests: 15 OK (python -I tests/test_dl_remote_telemetry.py, rerun after the fix). NOT done: tier B (frames, SAT ticks, events) needs a PocketBase token, none available; no push.
<!-- SECTION:NOTES:END -->

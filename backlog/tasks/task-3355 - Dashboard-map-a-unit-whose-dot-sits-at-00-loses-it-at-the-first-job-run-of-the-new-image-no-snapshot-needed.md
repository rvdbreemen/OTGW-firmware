---
id: TASK-3355
title: >-
  Dashboard map: a unit whose dot sits at 0,0 loses it at the first job run of
  the new image (no snapshot needed)
status: To Do
assignee: []
created_date: '2026-12-10T06:28:32Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1260000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Review finding of the 0.9.0 plan: map_location treats 0,0 as not set, so an existing day row with lat 0 and lon 0 stops showing a dot at once, not after the next snapshot. The deploy plan flags such units before the deploy (snap.py zero yes, Z0) and expects U0 minus Z0. Follow-up: decide whether the device page should say why there is no dot (location is 0,0) and tell the owner, instead of a silent loss. Behaviour change accepted by the coordinator 2026-12-10 00:52.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Decision: silent hide or visible reason on the device page
- [ ] #2 If a reason is shown: red test first, no coordinates in the text
<!-- AC:END -->

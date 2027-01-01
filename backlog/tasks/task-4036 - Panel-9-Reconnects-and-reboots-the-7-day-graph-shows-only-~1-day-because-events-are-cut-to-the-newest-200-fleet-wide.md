---
id: TASK-4036
title: >-
  Panel 9 Reconnects and reboots: the 7-day graph shows only ~1 day because
  events are cut to the newest 200 fleet-wide
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-01 15:27'
updated_date: '2027-01-01T15:45:00Z'
labels:
  - bug
milestone: 0.17.0
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (terminal, screenshot panel 9 'Reconnects and reboots'): why does the graph remember only ~1 day instead of 7? Cause in OTGW-dashboard: app/dashboard/jobs.py:810 out['events'] = sorted(events)[-200:] cuts the 7-day list to the newest 200 events fleet-wide; with ~23 gateways MQTT up/down that is ~1 day while the card says 'Last 7 days'. Data exists (cache 30 days; stats.py:145 evl per unit/day max 200; filter t >= week in jobs.py:803-809). Frontend stats.js:84-89 draws all ST.events in the 7-day window. Fix the truncation so all events in the 7-day window come along (or a defensible upper bound + honest card text); check payload size; test with many events over 7 days (old: missing, new: all visible); mind stats.py:145 cap and TASK-4032 (full screen panel 9). Owner @claude-dashboard-builder; milestone 0.17.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With many events over 7 days the panel 9 graph shows all events in the 7-day window (or a defensible bound with honest card text); a test is red on the old code.
- [ ] #2 Payload size for the panel stays acceptable.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 15:44 real cause in 0.16.0: stats.py cap_events (EVL_MAX 200) via screen_events over the whole fleet (not only jobs.py:810); builder removes that fleet cap, per-unit/day limit stays.
<!-- SECTION:NOTES:END -->

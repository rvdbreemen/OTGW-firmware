---
id: TASK-4036
title: >-
  Panel 9 Reconnects and reboots: the 7-day graph shows only ~1 day because
  events are cut to the newest 200 fleet-wide
status: In Progress
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-01T15:27:00Z'
updated_date: '2027-01-01T16:15:00Z'
labels:
  - bug
milestone: 0.17.0
dependencies: []
priority: high
field_updated_at:
  status: '2027-01-01T16:01:20.664Z'
  content: '2027-01-01T16:01:20.664Z'
workflow_history:
  - at: '2027-01-01T16:01:20Z'
    from: To Do
    status: In Progress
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

2027-01-01, Claude-dashboard-builder: claimed, lane/claude-events-7days in OTGW-dashboard, built on TASK-4032. Finding: in 0.16.0 the limit is in stats.py cap_events (EVL_MAX 200) called by screen_events over the whole fleet, not in jobs.py:810. Live 16:45: 200 events span 23.8 hours (23 units). The stored statistics row may hold 2 MB (dash_aggregates.data maxSize) and a larger one fails the whole run, so a wide limit stays and the card says so when it is reached.

2027-01-01 16:14 limit cannot disappear fully (PB row max 2 MB; above 2 MB the whole run fails) -> new limit 5000 events / 2000 crashes (~1400/week now; 100 units worst case 1.7 MB); card says 'complete from' when the limit is hit; per unit/day 200 stays. Coordinator agrees. Lane c7d71c4 (16 backend tests green, old 200/1449 red, new 1449 green); verification after bench klaar (~19:20); 4032 lane 17d44ad step 3 UX-review.
<!-- SECTION:NOTES:END -->

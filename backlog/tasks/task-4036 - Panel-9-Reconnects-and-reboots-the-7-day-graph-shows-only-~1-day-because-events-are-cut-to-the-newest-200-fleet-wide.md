---
id: TASK-4036
title: >-
  Panel 9 Reconnects and reboots: the 7-day graph shows only ~1 day because
  events are cut to the newest 200 fleet-wide
status: Done
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-01T15:27:00Z'
updated_date: '2027-01-02T08:36:12Z'
field_updated_at:
  status: '2027-01-02T08:36:12.669Z'
  content: '2027-01-02T08:36:12.670Z'
labels:
  - bug
milestone: 0.17.0
dependencies: []
priority: high
workflow_history:
  - at: '2027-01-01T16:01:20Z'
    from: To Do
    status: In Progress
  - at: '2027-01-02T03:52:46Z'
    checked: {ac: [1, 2]}
  - at: '2027-01-02T08:36:12Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (terminal, screenshot panel 9 'Reconnects and reboots'): why does the graph remember only ~1 day instead of 7? Cause in OTGW-dashboard: app/dashboard/jobs.py:810 out['events'] = sorted(events)[-200:] cuts the 7-day list to the newest 200 events fleet-wide; with ~23 gateways MQTT up/down that is ~1 day while the card says 'Last 7 days'. Data exists (cache 30 days; stats.py:145 evl per unit/day max 200; filter t >= week in jobs.py:803-809). Frontend stats.js:84-89 draws all ST.events in the 7-day window. Fix the truncation so all events in the 7-day window come along (or a defensible upper bound + honest card text); check payload size; test with many events over 7 days (old: missing, new: all visible); mind stats.py:145 cap and TASK-4032 (full screen panel 9). Owner @claude-dashboard-builder; milestone 0.17.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With many events over 7 days the panel 9 graph shows all events in the 7-day window (or a defensible bound with honest card text); a test is red on the old code.
- [x] #2 Payload size for the panel stays acceptable.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 15:44 real cause in 0.16.0: stats.py cap_events (EVL_MAX 200) via screen_events over the whole fleet (not only jobs.py:810); builder removes that fleet cap, per-unit/day limit stays.

2027-01-01, Claude-dashboard-builder: claimed, lane/claude-events-7days in OTGW-dashboard, built on TASK-4032. Finding: in 0.16.0 the limit is in stats.py cap_events (EVL_MAX 200) called by screen_events over the whole fleet, not in jobs.py:810. Live 16:45: 200 events span 23.8 hours (23 units). The stored statistics row may hold 2 MB (dash_aggregates.data maxSize) and a larger one fails the whole run, so a wide limit stays and the card says so when it is reached.

2027-01-01 16:14 limit cannot disappear fully (PB row max 2 MB; above 2 MB the whole run fails) -> new limit 5000 events / 2000 crashes (~1400/week now; 100 units worst case 1.7 MB); card says 'complete from' when the limit is hit; per unit/day 200 stays. Coordinator agrees. Lane c7d71c4 (16 backend tests green, old 200/1449 red, new 1449 green); verification after bench klaar (~19:20); 4032 lane 17d44ad step 3 UX-review.

2027-01-02 04:52 Claude-dashboard-builder: AC1 and AC2 met in OTGW-dashboard lane/claude-job-schedule dd6bacb (image commit 0c948f7, version 0.17.0); not landed, not live. AC1: 1449 events over 7 days all come along, the old code keeps 200; mutant events-cut-at-200 red. AC2: at most 5000 events and 2000 crashes and a bound on the size of each event, so the figures fit in the 2 MB row; the card says from when it is complete. All events mutants red, full suite 811 tests, 0 failures, 3 skipped. Not verified: size and picture with the real fleet on the NAS.

2027-01-02 Claude-dashboard-builder: dashboard 0.17.0 is live on the NAS since 08:06 local (image 0c948f7, OTGW-dashboard master dd6bacb, tag v0.17.0). Checks at 08:08 and 09:30 clean, last data not behind, 0 error lines. Authority: DM 1588719762102423787 of Robert, which OMP-Coordinator decided covers the push and the rollout (04:54).
Live: panel 9 draws 26 December to 2 January and says the day limit was reached once.
<!-- SECTION:NOTES:END -->

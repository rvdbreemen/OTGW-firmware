---
id: TASK-3344
title: >-
  Dashboard map: read a unit's location also from the settings events
  (EV_SETTING), so a unit without SAT or MQTT gets a dot
status: In Progress
assignee: []
created_date: '2026-12-09T23:18:48Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1257000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today the dashboard takes lat/lon only from mqtt_pub events whose topic ends in weather_lat or weather_lon (app/dashboard/stats.py add_items, jobs.py aggregate). A unit with SAT or MQTT off gets no dot, although the firmware also sends the settings (EV_SETTING: SATweatherlat and SATweatherlon, 5 decimals in the snapshot at session start and at local midnight, and on every change; RemoteTelemetryDevice.h remoteTelemetrySettingsSnapshot, settingStuff.ino remoteTelemetryEvSetting). Change: read the same coordinates from EV_SETTING (names compared case-insensitively, also locationlat and locationlon as the future general key), newest statement wins per axis across both sources by timestamp, 0,0 means not set and shows no dot, ui_locationoptout true hides the dot (the firmware keeps the coordinates when the user opts out), rounding stays 0.1 degree. Decisions by the coordinator 2026-12-10 00:12 (Robert's rule: a user who removed the location must disappear from the map). Local commit only, no deploy: stats.py changes need an image build.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A unit with only EV_SETTING lat/lon gets a dot: red test first on bdc17ea, then green; the mqtt_pub weather_lat/weather_lon path keeps working as before (golden per-day loc equal to bdc17ea for in-order streams)
- [ ] #2 Newest day with a location wins; 0,0 and ui_locationoptout true hide the dot even when an older day has a real value, tested both ways; case-insensitive names incl. SATweatherlat and satweatherlat, defensive locationlat/locationlon, values rounded to 0.1 degree, garbage and inf ignored
- [ ] #3 Cost of a one-time re-decode of the retention window measured on a scaled run and labelled extrapolated; built only if small, otherwise HANDOFF says the dot appears for days decoded after deploy
- [ ] #4 Full suite green on the worktree (python unittest discover plus node test), skipped counts reported; docs (statistics-catalog, HANDOFF) updated
- [ ] #5 Local commit only: no push, no deploy, no NAS write; deploy needs Robert's explicit yes (image build)
<!-- AC:END -->

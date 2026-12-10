---
id: TASK-3344
title: >-
  Dashboard map: read a unit's location also from the settings events
  (EV_SETTING), so a unit without SAT or MQTT gets a dot
status: Done
assignee: []
created_date: '2026-12-09T23:18:48Z'
updated_date: '2026-12-10T21:00:45Z'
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
- [x] #1 A unit with only EV_SETTING lat/lon gets a dot: red test first on bdc17ea, then green; the mqtt_pub weather_lat/weather_lon path keeps working as before (golden per-day loc equal to bdc17ea for in-order streams)
- [x] #2 Newest day with a location wins; 0,0 and ui_locationoptout true hide the dot even when an older day has a real value, tested both ways; case-insensitive names incl. SATweatherlat and satweatherlat, defensive locationlat/locationlon, values rounded to 0.1 degree, garbage and inf ignored
- [x] #3 Cost of a one-time re-decode of the retention window measured on a scaled run and labelled extrapolated; built only if small, otherwise HANDOFF says the dot appears for days decoded after deploy
- [x] #4 Full suite green on the worktree (python unittest discover plus node test), skipped counts reported; docs (statistics-catalog, HANDOFF) updated
- [x] #5 Local commit only: no push, no deploy, no NAS write; deploy needs Robert's explicit yes (image build)
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done and live. A unit without SAT or MQTT now gets a map dot from its settings events (EV_SETTING: SATweatherlat/lon, locationlat/lon), 0.1 degree, newest statement wins, 0,0 and ui_locationoptout hide the dot. Evidence per AC (OTGW-dashboard repo; recorded numbers, NOT re-run in this session):
#1 tests/test_map_location.py, 30 tests, red on the app of bdc17ea (18 of 30 red, the 12 controls stay green), green after; golden per-day loc of 9 mqtt-only streams equals bdc17ea. docs/HANDOFF.md section 27.
#2 the same 30 tests: newest day wins, 0,0 and opt-out hide an older real value (both ways, a newer false brings the dot back), names case-insensitive incl. SATweatherlat and satweatherlat, locationlat/lon, 0.1 degree rounding, garbage and inf ignored. map-* mutants all RED (20 of 20 with the pass1 ones, docs/DEPLOY-0.9.0.md section 8).
#3 cost of a one-time re-decode measured four ways (tests/bench_loc_redecode.py and the HANDOFF 24 and jobs.py figures: about 10 to 44 min for 26 h, 4.5 to 20 h for 30 days, labelled extrapolated); not built, consequence written (a settings-only unit gets its dot within about 24 h). Live after the image: units_with_lat 7 and map_dots 7, one unit gained its dot at once (DEPLOY-0.9.0 section 10).
#4 full suite 288 tests OK, 0 skipped, node 7 of 7 on the combined build ccc2356 (DEPLOY-0.9.0 section 8); docs: HANDOFF section 27, and docs/statistics-catalog.md row 23 (sources, 0.1 degree, null / 0,0 / opt-out), added 2026-12-10 in dashboard commit d9151ff.
#5 held at build time (local commit only), then deployed under Robert's go of 2026-12-10 (image live the same morning, HANDOFF section 29).
Not verified: HANDOFF 27 'Not checked' (a real unit's setting events in real payloads; the exact text the REST handler passes for a JSON boolean opt-out).
<!-- SECTION:FINAL_SUMMARY:END -->

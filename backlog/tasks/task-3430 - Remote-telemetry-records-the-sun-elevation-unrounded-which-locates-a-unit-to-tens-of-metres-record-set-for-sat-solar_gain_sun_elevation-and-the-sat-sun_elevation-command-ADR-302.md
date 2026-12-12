---
id: TASK-3430
title: >-
  Remote telemetry records the sun elevation unrounded, which locates a unit to
  tens of metres: record set for sat/solar_gain_sun_elevation and the
  sat/sun_elevation command (ADR-302)
status: In Progress
assignee:
  - '@otgw-poc-dev'
created_date: '2026-12-12T01:58:25Z'
updated_date: '2026-12-12T02:05:06Z'
labels:
  - remote-telemetry
  - privacy
milestone: 2.0.0
dependencies: []
references:
  - OTGW-architect-evidence/2026-12-12/p5-sun-elevation-result.md
  - backlog/tasks/task-3423
  - src/OTGW-firmware/localRecording.h
  - src/OTGW-firmware/SATcontrol.ino
priority: high
ordinal: 1363000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
WHY. Architect simulation P5 (2026-12-12, OTGW-architect-evidence/2026-12-12/p5-sun-elevation-result.md, port validated against the real satSunElevationDeg block, max difference 5e-10 degree): with today's rule one day of recorded sat/solar_gain_sun_elevation narrows the 0.1 degree cell (about 11 by 7 km) to within about 30 to 70 m of the true location, one week to within 15 to 20 m. Coarser rounding only slows it (whole degrees: 0.1 to 0.5 km after a week; 5 degree steps: 0.3 to 4 km), because the 7 to 11 min heartbeat resamples at fresh moments. Coordinator decision 2026-12-12: a compliance defect against ADR-302:123 (never collected: 'A precise location. The weather location is rounded to 0.1 degree'), fixed, Robert is told and may object. CODE PATH: the exact settings lat/lon feed satSunElevationDeg every 30 s (SATcontrol.ino:3564, :8707); publishIfChangedF sends sat/solar_gain_sun_elevation when it moves 0.1 or on the heartbeat, 1 decimal (SATcontrol.ino:5696-5697, SATmqttPublish.cpp:203, :218); sendMQTTData records it as EV_MQTT_PUB with a ms time (MQTTstuff.ino:2178). The lat/lon rule (diagTopicIsLocation and diagRedactTopicValue, localRecording.h:309-317) does not cover it. The incoming Home Assistant command set/<node>/sat/sun_elevation (MQTTstuff.ino:726, SATcontrol.ino:3485-3496) is recorded as EV_MQTT_IN at the sender's precision. WHAT. In the recorder, record the value 'set' instead of the number for the published topic sat/solar_gain_sun_elevation and for the incoming sat/sun_elevation command: the same kind of rule as diagRedactTopicValue, matched on an exact topic segment, case-insensitive, like the TASK-3423 P2 rule. The SAT control path and the publish to the user's own broker do not change. The dashboard can recompute the elevation from the 0.1 degree location and the event time; the worst error of that is 0.065 degree over a year at a cell corner (35 to 60 N), below today's 0.1 publish step. STORED DATA: records already stored carry this elevation series, and for an opted-in unit it locates the unit within tens of metres. That makes the stored-data question (Robert's morning list item 11) heavier; AC5 extends the TASK-3423 AC3 count. LINKS: sibling of TASK-3423 (location leak of the weather lat/lon); it rides the same stacked build; otgw-poc-dev codes it after TASK-3423 P4; the coordinator assigns.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Read-only trace, with file:line, of every place where the sun elevation or a value derived from it reaches the recorder: at least sat/solar_gain_sun_elevation, the incoming sat/sun_elevation command, sat/weather/is_day, the solar gain detected and cleared lines (SATcontrol.ino:8043, :8056), the SATT_SUN classification (SATcontrol.ino:6839) and any SATTICK, debug or REST path. Per place: what is recorded, at which time resolution, and a verdict (locates below 0.1 degree, or a coarse threshold event, with the reason). The trace goes into the task notes; every place that locates below 0.1 degree gets the set rule in this task
- [ ] #2 A host test on the real recorder code (localRecording.h diagPrepareMqtt, reached through the real remoteTelemetryEvMqttPub and remoteTelemetryEvMqttIn path) shows the value recorded as set for sat/solar_gain_sun_elevation and for the sat/sun_elevation command, also in upper case, with a trailing extra segment and with an empty level; a non-elevation topic keeps its value. Red on the code before the fix, green on the fix
- [ ] #3 Stream check on a synthetic run: a synthetic day of elevation publishes and commands goes through the real encoder and is decoded back; the decoded events for both topics are all present and carry set, and no numeric elevation value remains. The command and the counts go into the task notes
- [ ] #4 The dashboard decoder shows the set value for both topics without an error (checked against the decoder, not assumed). If it needs a change, a follow-up task is named in the Final Summary
- [ ] #5 The read-only stored-data count of TASK-3423 AC3 gets one more scan rule: per unit (4-character prefix), the count of stored records with a numeric sat/solar_gain_sun_elevation or sat/sun_elevation value and their date range, from local pulls only, never printing a value. The result goes to the coordinator for Robert (morning list item 11)
- [ ] #6 python evaluate.py --quick shows no new FAIL. The commit carries its own prerelease bump (bin/bump-prerelease.sh). An esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [ ] #7 otgw-bench-tester flashes that build (the stacked build with TASK-3423), checks the unit reports the githash, and shows on a real record (local download) with SAT on that sat/solar_gain_sun_elevation carries set. One line in the build ledger; the bench-tester ticks this AC itself
<!-- AC:END -->

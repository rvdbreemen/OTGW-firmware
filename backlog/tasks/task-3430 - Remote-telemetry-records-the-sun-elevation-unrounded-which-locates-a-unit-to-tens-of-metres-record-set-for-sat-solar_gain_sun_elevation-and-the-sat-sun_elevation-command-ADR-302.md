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
updated_date: '2026-12-12T02:16:40Z'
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
- [x] #1 Read-only trace, with file:line, of every place where the sun elevation or a value derived from it reaches the recorder: at least sat/solar_gain_sun_elevation, the incoming sat/sun_elevation command, sat/weather/is_day, the solar gain detected and cleared lines (SATcontrol.ino:8043, :8056), the SATT_SUN classification (SATcontrol.ino:6839) and any SATTICK, debug or REST path. Per place: what is recorded, at which time resolution, and a verdict (locates below 0.1 degree, or a coarse threshold event, with the reason). The trace goes into the task notes; every place that locates below 0.1 degree gets the set rule in this task
- [ ] #2 A host test on the real recorder code (localRecording.h diagPrepareMqtt, reached through the real remoteTelemetryEvMqttPub and remoteTelemetryEvMqttIn path) shows the value recorded as set for sat/solar_gain_sun_elevation and for the sat/sun_elevation command, also in upper case, with a trailing extra segment and with an empty level; a non-elevation topic keeps its value. Red on the code before the fix, green on the fix
- [ ] #3 Stream check on a synthetic run: a synthetic day of elevation publishes and commands goes through the real encoder and is decoded back; the decoded events for both topics are all present and carry set, and no numeric elevation value remains. The command and the counts go into the task notes
- [ ] #4 The dashboard decoder shows the set value for both topics without an error (checked against the decoder, not assumed). If it needs a change, a follow-up task is named in the Final Summary
- [ ] #5 The read-only stored-data count of TASK-3423 AC3 gets one more scan rule: per unit (4-character prefix), the count of stored records with a numeric sat/solar_gain_sun_elevation or sat/sun_elevation value and their date range, from local pulls only, never printing a value. The result goes to the coordinator for Robert (morning list item 11)
- [ ] #6 python evaluate.py --quick shows no new FAIL. The commit carries its own prerelease bump (bin/bump-prerelease.sh). An esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [ ] #7 otgw-bench-tester flashes that build (the stacked build with TASK-3423), checks the unit reports the githash, and shows on a real record (local download) with SAT on that sat/solar_gain_sun_elevation carries set. One line in the build ledger; the bench-tester ticks this AC itself
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-12 AC1 trace (otgw-poc-dev), read-only, every cite opened in lane/poc-locleak at 85d495b30 (src equal to origin/dev cd095d349 plus the TASK-3423 commits). Method: grep of every use of fSunElevation, sunElevation, sun_elevation, solar_gain, is_day in src/OTGW-firmware, then each hit opened. Where the value is computed: satSunElevationDeg from the exact setting latitude and longitude every control pass (SATcontrol.ino 3564 via 3557-3567, called at 8707); an external value from sat/sun_elevation wins while younger than 1 h (3547-3560, handler 3485-3498).

PATH 1, EV_MQTT_PUB of sat/solar_gain_sun_elevation: publishIfChangedF at SATcontrol.ino 5696-5697 (tolerance 0.1, 1 decimal, heartbeat 7 to 11 min) then SATmqttPublish.cpp 198-225 (dtostrf, sendMQTTData) then MQTTstuff.ino 2191 remoteTelemetryEvMqttPub(topic, json). Recorded: the number at 1 decimal with a millisecond time. VERDICT: locates below 0.1 degree (the architect's p5-sun-elevation-result.md, port checked against the real satSunElevationDeg). Gets the set rule. The line Sending MQTT ... Message at MQTTstuff.ino 2185 is already telnet-only (mute pair at 2182-2188, TASK-2901) and so is the PROGMEM variant at 2238-2250.

PATH 2, EV_MQTT_IN of the sat/sun_elevation command: MQTTstuff.ino 868 remoteTelemetryEvMqttIn(topic, msgPayload, ...) before the dispatcher; the table row is MQTTstuff.ino 727, the handler 658 calling satHandleSunElevation (SATcontrol.ino 3485, the only caller). Recorded: the payload exactly as Home Assistant sent it (any precision, the tester's HA computes it from its own home location, which can be the same place) with a millisecond time. VERDICT: locates, at least as finely as path 1. Gets the set rule. The two echo lines of this command (MQTTstuff.ino 832 Message arrived, 949 MQTT SAT cmd) were made telnet-only in TASK-3423 commit 1798f1059, test tests/test_mqtt_echo_mute_real.py.

PATH 3, NEW, not in the architect's list: SATTraceTf(PSTR(SAT: sun elevation set to %.1f deg), elev) at SATcontrol.ino 3497, printed for every external value. It is recorded by default: DEBUG_GATED records a category when the recorder mask holds it (debugStuff.h 128-129), the default mode records every log flag including sattrace (RemoteTelemetryPolicy.h 130-134) and the mask starts at REMOTE_ALL (RemoteTelemetryDevice.h 1011, remoteTelemetryRecords at 1015). Recorded: the external elevation at 0.1 degree as a typed float token, one line per command, with the line time. VERDICT: locates, so a set rule on the two MQTT events alone would leave the number in the record. Fix planned: the same remoteTelemetryMute pair as the two echo lines, so telnet keeps the number and the record gets no line; the EV_MQTT_IN event of the same command then holds set.

COARSE, no set rule in this task. (a) Solar gain lines: SATDebugTln SAT: solar gain detected (SATcontrol.ino 8043), solar gain cleared (8056), sun elevation data stale (8017), and the sat/solar_gain bool publish (5694). No number. The time of a detect needs a rise rate above the setting, modulation below 20 percent and open valves for a sustained 10 minutes (8030-8047) as well as an elevation at or above the minimum (8019), so it is not an elevation crossing time; cleared has no sun condition (8051-8057). (b) Tuner: satTuneTickReason returns SATT_SUN when the elevation is 12 degrees or more (SATcontrol.ino 6839, SAT_CT_SUN_MAX_DEG in SATcurveTune.h 25), fed from SATcontrol.ino 9045. It reaches the record only as the hour's FIRST reason (satTuneNoteReason 6896-6899) in SATTUNEH reason=sun (7496-7501) and as the integer counter sat/curve_tune/excluded_hours/sun (5665-5666 into EV_MQTT_PUB). Resolution: one hour, no elevation number. (c) is_day: SATweather.ino 309 reads the service's is_day field, 345 prints Day/Night, 769 publishes sat/weather/is_day as 1 or 0. One bit that the weather service computes for the requested coordinates (request format at SATweather.ino 100-105 with %.4f); its time step I did not check here. The dither argument of the architect's p5 report applies to any threshold crossing in principle, but none of (a) to (c) was quantified. I am NOT claiming these are safe at 0.1 degree; I am saying they carry no elevation number and a resolution of at least one hour (a, b) or one service step (c), and they are not changed here. Question for the architect: does his simulation harness cover an hour-resolution or one-bit crossing series?

NOT RECORDED. (d) SATTICK: the two formats (SATcontrol.ino 8595 and 9066) carry no sun or elevation field; a grep of every Debug, Trace and Tick statement in SATcontrol.ino, SATcycles.ino, SATweather.ino, SATcurveTune.h and SATmqttPublish.* for sun or elev finds only lines 3497 and 8017. (e) REST: sun_elevation and sun_elevation_source sit in the SAT status JSON (SATcontrol.ino 5113-5118) which is a response; the recorder keeps route, method and status of a REST call (restAPI.ino 3175, 3182). Request bodies are recorded (restAPI.ino 3052) but no route sets the elevation (the only caller of satHandleSunElevation is the MQTT table). (f) The setting satsolarminelev is a user threshold, not derived from the location. (g) Dashboard decoder: OTGW-dashboard/app/dashboard/stats.py reads an mqtt_pub value as a number only when the topic ends in weather_lat or weather_lon (lines 125-133, inside try/except); nothing reads an elevation topic, so set cannot raise there. To be confirmed on a real decode in AC3 and AC4.

Correction to the AC1 trace above (line numbers re-read): the mute pair around the Sending MQTT debug line of sendMQTTData is MQTTstuff.ino 2183-2187 (the debug line at 2185) and around the PROGMEM variant 2236-2245 (debug lines 2238-2243), not 2182-2188 and 2238-2250. The mute pairs of the two echo lines are 830-838 (Message arrived at 832) and 947-951 (MQTT SAT cmd at 949). The solar gain clear block starts at SATcontrol.ino 8049 (the line SAT: solar gain cleared stays at 8056). No verdict changes.
<!-- SECTION:NOTES:END -->

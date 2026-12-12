---
id: TASK-3341
title: >-
  Location as a general setting (settings.location) with unchanged telemetry
  wire names, and every location change synced to the remote telemetry device
  record (firmware; ADR-336, ADR-337)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-09T23:07:45Z'
updated_date: '2026-12-12T00:42:10Z'
labels:
  - remote-telemetry
  - settings
  - sat
milestone: 2.0.0
dependencies: []
references:
  - >-
    docs/adr/ADR-336-the-location-becomes-a-general-setting-asked-in-onboarding-and-required-for-remote-telemetry-with-unchanged-telemetry-wire-names-amends-adr-318-and-adr-299.md
  - >-
    docs/adr/ADR-337-the-remote-telemetry-device-record-carries-the-location-at-0-1-degree-and-every-location-change-reaches-it-amends-adr-302-and-adr-318.md
priority: high
ordinal: 1301000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Firmware part of ADR-336 and ADR-337 (both Proposed). Robert approved the backward-compatible proposal on 2026-12-09 ('Akkoord, maak ADR's en taken', interactive, relayed by the coordinator). Move the location from settings.sat (SATweatherlat/SATweatherlon) to settings.location (locationlat/locationlon) while every name a decoder or dashboard reads stays as it is: EV_SETTING field SATweatherlat/SATweatherlon and the MQTT topics sat/weather_lat|lon. Add the device-record sync of ADR-337: own PATCH devices.lat/lon at 0.1 degree, flag remoteTelemetryLocSynced. Robert 2026-12-09 (CLI, relayed verbatim by the coordinator): 'Als de locatie van een unit aangepast wordt, moet dit altijd doorgegeven worden aan remote telemetry als dat aanstaat.' Ship rule: the PocketBase schema of the poc-dev task is live before this goes into a public beta; without it the firmware is safe (a non-auth 4xx is counted, not retried every minute). Implementation order: this task first, then the web UI and poc-dev tasks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 settings.location.fLat/fLon (ADR-051 section) replace settings.sat.fWeatherLat/Lon; SAT weather and sun read settings.location; the ini reader accepts SATweatherlat/SATweatherlon as aliases and the new key wins when both are present, in either line order (host test)
- [ ] #2 In 2.0.x writeSettings() writes both the new and the old keys; host test: an ini written by the fix and read by the parser at origin/dev e737f1596 gives the same location (downgrade)
- [ ] #3 REST POST accepts locationlat/locationlon and the aliases satweatherlat/satweatherlon; REST GET returns both pairs; the MQTT topics sat/weather_lat|lon (state and command) are unchanged and tests/test_sat_weather_location_mqtt_3016.py stays green
- [ ] #4 Wire names (host test on the real updateSetting() and snapshot code): via the new key, the REST alias in lower case and the MQTT command, the EV_SETTING field is exactly SATweatherlat/SATweatherlon at 0.1 degree and decodes with tools/remote-telemetry/otrec.py; a mutant that emits locationlat goes red; an ini with both key pairs gives exactly one pair in the snapshot
- [ ] #5 Telemetry off: nothing leaves the unit (no connection, no PATCH; host test on the task loop); switching telemetry on later: the first sync sends the current location, also when it changed while telemetry was off, and the session-start snapshot carries it
- [ ] #6 Setting ui_locationoptout to true clears the location to 0,0 inside updateSetting(), on every path (host test); the device record then gets null
- [ ] #7 consent_ver is unchanged (a test pins it); tests/remote_telemetry_privacy_sample.cpp, test_sat_static_echo_3129.py, test_location_optout_setting.py and test_sat_sun_elevation.py stay green; docs/telemetry/field-list.md lists devices lat/lon and its version line moves
- [ ] #8 Bench by otgw-bench-tester with telemetry on: a location change through the web UI, REST and MQTT each shows in the device record within 120 s; a reboot keeps it; with telemetry off no request leaves the unit (telnet log); ledger line
- [ ] #9 python evaluate.py --quick shows no new FAIL; python scripts/run_tests.py is green; the firmware commit carries its own prerelease bump
- [ ] #10 Robert's sixth requirement, every path (host test calling the real updateSetting(), snapshot and sync code): web UI dialog POST, REST POST with new and alias keys, MQTT sat/weather_lat|lon command, settings.ini upload plus reboot, opt-out (location cleared: null), boot with a changed ini; with telemetry on each yields the EV_SETTING item under the old wire name AND bumps remoteTelemetryLocGen, and the next upload sends a separate PATCH ?fields=id,lat,lon with 1 decimal or null; red on origin/dev e737f1596 for the device-record part
- [ ] #11 Sync state is a generation pair (remoteTelemetryLocGen, remoteTelemetryLocSyncedGen), not a bool: the task reads the generation before the coordinates and marks only that generation synced; host test: a location change during a running PATCH is sent afterwards (a bool mutant goes red)
- [ ] #12 Failure and offline (host test): no answer, 5xx or 401 keep it unsynced and the PATCH rides on the next upload under the existing backoff; a non-auth 4xx, or a 200 whose echo lacks the sent lat/lon, counts loc_sync_fail and waits for the next token refresh (at most 4 tries an hour); every login and token refresh compares the record's lat/lon (remoteTelemetryTakeAuth) and marks synced when equal, unsynced when different; offline the change goes out with the first upload after the return; after a reboot the first upload sends the current value unless the login reply already holds it; no NVS write
- [ ] #13 A location change through the API applies at once: RAM, the sun calculation and a rescheduled weather fetch for the new place within 60 s (red on origin/dev e737f1596 for the weather part, green on the fix); a change to 0,0 (cleared or opt-out) starts no fetch, the guard of SATweather.ino:480-483 and :634 now reads settings.location (host test)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
2026-12-12 otgw-dev. Two slices, coordinator OK. SLICE A (unblocks TASK-3342 and TASK-3346, covers AC1 AC2 AC3 AC4 AC6 AC7 without the field-list line, AC13 and the host-test part of AC9): (1) tests first, tests/test_location_setting_3341.py cuts the REAL updateSetting() setter blocks, the ini writer and the ini reader, red on c78afa2af; (2) new settings.location section with fLat and fLon, type header per ADR-079 and ADR-081, replacing settings.sat.fWeatherLat and fWeatherLon (SATtypes.h:586-587); (3) readers switched: SATcontrol.ino:3585 and 3589 and 5922-5923, SATweather.ino:338 470-471 480 634 684-685, so the 0,0 guard reads settings.location (ADR-336 Decision 6); (4) settingStuff.ino: writer dual-writes locationlat and locationlon plus SATweatherlat and SATweatherlon (447-448), setter blocks (1378-1379) accept both spellings onto one field, the new key wins by an explicit rule and not by line order, ui_locationoptout true clears the location to 0,0 inside updateSetting() (1130); (5) restAPI.ino: GET returns both pairs (4679-4681), POST list takes locationlat, locationlon and the satweatherlat and satweatherlon aliases (4934); MQTT command path and topics sat/weather_lat and sat/weather_lon stay (MQTTstuff.ino:672-673 and 787-788, SATcontrol.ino:5922-5923); (6) ONE shared translation function maps locationlat, locationlon, satweatherlat, satweatherlon (case-insensitive) to SATweatherlat and SATweatherlon at both EV_SETTING emit points (settingStuff.ino:1572 and the snapshot RemoteTelemetryDevice.h:1617), the snapshot skips an old ini key when the new key is present, rounding to 0.1 degree stays on the name ending (localRecording.h:75-80); (7) a location change reschedules the weather fetch within 60 s and a change to 0,0 starts none; (8) consent_ver pinned by a test. Mutants: emit locationlat on the wire, old key wins, opt-out not cleared, guard reads the old field. Neighbours that must stay green: tests/test_sat_weather_location_mqtt_3016.py, test_sat_static_echo_3129.py, test_location_optout_setting.py, test_sat_sun_elevation.py, tests/remote_telemetry_privacy_sample.cpp, test_sat_tolerance_band-style shared harnesses that cut SAT code. SLICE B (second build, AC5 AC10 AC11 AC12 and the field-list line of AC7, then bench AC8 for both): ADR-337 device record sync in RemoteTelemetryDevice.h: generation pair remoteTelemetryLocGen and remoteTelemetryLocSyncedGen, own PATCH with fields id lat lon at 1 decimal or null, the value rounded to 0.1 degree BEFORE any float32 conversion or sent as text (poc-dev leak fix TASK-3423, coordinate with otgw-poc-dev), echo check, 4xx and 5xx and 401 rules, compare at login and token refresh. Gates per slice: host tests red on the old code and green on the fix, python evaluate.py --quick, own bump via bin/bump-prerelease.sh (beta.612 stacked on 3422 tip c78afa2af), local commit, build and bench only on the coordinator slot, no push without a slot. Register entries relevant to the location in SAT are checked by number before the weather behaviour changes; the boiler control does not change.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
ADR-336 and ADR-337 stay Proposed until this task, the web UI task and the poc-dev task have passed; Robert accepts them. Compatibility proposal approved 2026-12-09: scratchpad PROPOSAL_LOC_COMPAT.md, summarised in both ADRs. The debug lines restAPI.ino:5010-5014 and settingStuff.ino:952 print the received field name and may show locationlat; no decoder reads them (left as is, ADR-336 Decision 3).

Architect 2026-12-10: AC 5, 6 and 9 of the first version were replaced after a review (bool flag could lose a change made during a PATCH; a 200 without the fields would count as synced; 0,0 must start no fetch). The replacements are the last four ACs. ADR-337 Decisions 2-4 hold the design.

2026-12-10 otgw-architect: ADR-336 and ADR-337 are Accepted (Robert, interactive 07:45 via the BlueFlame session, relayed by the coordinator: "Accepteren (Recommended)"). Decision 5 of ADR-337 (device location emptied 30 days after the newest batch, also on a deletion request) agreed at about 07:51: "Akkoord, 30 dagen (Recommended)". The ACs are unchanged; the host tests and the bench stay the evidence for this task.

Robert 2026-12-10, interactive 23:04: '3339 gating, 3338/3341/3342 niet'. This task is a Known issue for 2.0.0 stable, not a gate (class waivable, TASK-1740 plan table 2.4); it stays in the 2.0.0 milestone until Robert says otherwise.

2026-12-12 otgw-dev, PICKED UP in wt-3341 (branch lane/task-3341, stacked on the TASK-3422 tip c78afa2af because it also touches SATcontrol.ino and SATweather.ino; bump will be beta.612). Read so far, no code yet: ADR-336 and ADR-337 Decision and Decision Contract sections, the 13 ACs, and the 40 call sites of fWeatherLat, fWeatherLon, SATweatherlat, SATweatherlon, satweatherlat and weather_lat in src/OTGW-firmware (MQTTstuff.ino 4, SATcontrol.ino 6, SATtypes.h 2, SATweather.ino 7, localRecording.h 2, restAPI.ino 4, settingStuff.ino 4, settingsHelp.h 1, RemoteTelemetryDevice.h 1, data/v2.js 19 for the web UI task). Split agreed with the coordinator: slice B stays as AC items of this task, no new task id. Nothing built, nothing flashed, nothing pushed.
<!-- SECTION:NOTES:END -->

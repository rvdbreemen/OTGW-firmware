---
id: TASK-3423
title: >-
  Remote telemetry stores the weather location at full precision (float token
  and MQTT echo), against ADR-302 and ADR-318
status: In Progress
assignee:
  - '@otgw-poc-dev'
created_date: '2026-12-11T23:57:22Z'
updated_date: '2026-12-12T01:58:34Z'
labels:
  - remote-telemetry
  - privacy
milestone: 2.0.0
dependencies: []
references:
  - >-
    docs/adr/ADR-302-remote-telemetry-in-the-normal-build-what-is-collected-and-never-collected-consent-with-a-version-30-day-retention-deletion-on-request-the-collection-point-and-the-psram-gate.md
  - >-
    docs/adr/ADR-318-the-web-ui-may-call-two-named-third-party-https-services-from-the-user-s-browser-to-set-the-location-the-gateway-makes-no-call-itself.md
  - src/OTGW-firmware/SATweather.ino
  - src/OTGW-firmware/MQTTstuff.ino
  - src/OTGW-firmware/RemoteTelemetryCodec.h
priority: high
ordinal: 1357000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The remote telemetry recording stores the weather location finer than 0.1 degree, on two paths. (1) SATweather.ino:395 prints "Weather: fetching, location %.1f, %.1f (0.1 degree)" with _wxWork.fReqLat and _wxWork.fReqLon, which come from the raw setting (:470), saved with 5 decimals. On the token path the encoder ignores the .1 precision: DbgArgs::flt (RemoteTelemetryCodec.h:350-354) stores the float32 of the full value. A host harness on the real codec decodes the stored bytes as the float32 of the full input, for a synthetic example 10.1234 as 10.123400 and 20.5678 as 20.567801. (2) MQTTstuff.ino:939 MQTTDebugTf "MQTT SAT cmd: %s [%s]" stores the payload of set/<node>/sat/weather_lat and weather_lon verbatim, under the default recording mask, on every build. This breaks ADR-302 line 123 and its Must at line 164 ("Round the location to 0.1 degree") and the ADR-318 Must Not at line 204. It also refutes ADR-318 line 182 (TASK-3227 AC7 proves with a test that no coordinate finer than 0.1 degree reaches the stream): no test covers the token path, tests/remote_telemetry_privacy_sample.cpp:95-106 feeds printed text only. It is not one of the accepted residual cases of ADR-312 (line 87 names host names with an unknown ending and MQTT user names of one or two characters). Found in the TASK-3280 second read by otgw-architect (OTGW-architect-evidence/2026-12-12/task3280-second-read-verdict.md, section 0); cites opened again by otgw-docs and the coordinator at origin/dev ca016e563. Not verified: what PocketBase or a decoder shows (not read), and no run on a unit. Fix direction (architect): round in float32 space, at the call site or in the encoder. Rounding in double makes flt() reject the value (tok=2, it returns false when the double is not exactly a float32); the line then goes raw instead of the token path, and the architect notes it is then dropped.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The weather-fetch line stores no coordinate finer than 0.1 degree. A host test on the real RemoteTelemetryCodec.h encodes the SATweather.ino:395 format with a synthetic test coordinate of 4 decimals, for example lat 10.1234 and lon 20.5678, and searches the record bytes for the exact float32 of each full input (10.123400 and 20.567801). It finds them on the old code (red) and not on the fix (green). The line still goes to the token path (tok=0), not raw
- [x] #2 The MQTT SAT command echo at MQTTstuff.ino:939 stores no weather_lat or weather_lon payload finer than 0.1 degree. A host test is red on the old code and green on the fix
- [x] #3 Read-only check of what is already stored, using local pulls only (OTGW-field-data/remote-telemetry). Per unit (4-character prefix) report the count of records with a full-precision coordinate and the date range. Never print the coordinates; use no PocketBase credentials. The result goes to the coordinator for Robert, who decides on any deletion
- [x] #4 The privacy sample test (tests/remote_telemetry_privacy_sample.cpp) covers the token path for the location, so ADR-318 line 182 holds
- [ ] #5 python evaluate.py --quick shows no new FAIL. The commit carries its own prerelease bump (bin/bump-prerelease.sh). An esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [ ] #6 otgw-bench-tester flashes that build, checks the unit reports the githash, runs the tests it chooses, records a line in the build ledger and ticks this AC itself
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order (table signed 2026-12-12). Cites opened by otgw-docs at origin/dev ca016e563 (src identical to 22a571ae2 where noted). Text by otgw-architect (2026-12-12 00:48), confirmed by the coordinator; owner otgw-poc-dev, with otgw-dev for the firmware lines if needed. The example coordinate in AC1 is a synthetic value chosen by the coordinator; the values in the architect's first text were not confirmed synthetic and are not in this file.

2026-12-12 otgw-poc-dev, host evidence (folder OTGW-poc-dev-evidence/2026-12-12/locleak): new tests/test_remote_telemetry_location_leak.py (21 cases) on the real RemoteTelemetryCodec.h and the real remoteTelemetryPrintf: old code 12 of 21 red (AC1 synthetic 10.1234 / 20.5678 found as float32, MQTT echo wiring red), fix 21 of 21 green; 5 mutants of the encoder fix killed. Privacy sample (tests/remote_telemetry_privacy_sample.cpp) now has the token path: old code leaks lat-float32 and lon-float32, fix 0 hits, codec mutant leaks both. 103 affected test files pass (run_tests --changed, -j 2). evaluate --quick 111 checks, 104 passed, 0 failed. Cause: dbgConv dropped the printf precision, so %.1f stored the full float32 (SATweather.ino:338 and :395) and %.Ns stored the whole string; MQTTstuff.ino:939 and the arrival echo (:828, MQTT debug flag) and the rejection line in _satSetCoordinate echoed the payload as RAM %s. Fix: encoder rounds in float32 space at the printed precision (rint, half to even), cuts %.Ns, echoes are telnet only through remoteTelemetryMute, rejection line has no value. Not verified: MQTTstuff.ino is covered by a source-text test plus a muted-record test on the real recorder, not by a run of the file; bench AC6 closes it (MQTT weather_lat with a synthetic 4-decimal value, download the recording, find none). AC3 (stored data) comes from the count job, AC5 build pending, prerelease bump is beta.610 locally and is redone at the slot.

2026-12-12 AC3 (otgw-poc-dev): read-only count on the local pulls, counts only, no PocketBase. 357,011 rows scanned in 8 units, 0 decode errors; 670 rows in 4 units carry a coordinate finer than 0.1 degree in the weather-fetch line: qtoe 403 (2026-12-07 to 2026-12-11), yfhd 249 (2026-12-07 to 2026-12-11), lbtd 17 (2026-12-10), 3sbc 1 (2026-12-10); iyo7, rexa, vuon 0; wenu 9,520 rows not checked (no image of its build). Events (mqtt_pub, mqtt_in, rest_in, setting) 0 rows off the 0.1 degree grid; the MQTT SAT cmd echo of weather_lat or weather_lon appears in 0 rows. Limits: local copy only, about 7 days, the NAS holds more; the manual Coords line and a JSON payload under a setting topic were not scanned. Summary in OTGW-poc-dev-evidence/2026-12-12/coord_count/ac3_summary.md. Sent to the coordinator for Robert, who decides on any deletion or cleaner.

2026-12-12 AC3 follow-up: the stored-data decision (wait for the 30-day retention, build a cleaner, or delete rows) is open with Robert; the coordinator puts A, B or C to him by DM with the limits above. No NAS count and no cleaner work until he answers. The count script stays in the poc-dev session scratchpad and the summary in coord_count/ac3_summary.md for dashboard-builder if he picks B.

2026-12-12 second read by the architect (OTGW-architect-evidence/2026-12-12/task3423-locleak-verdict.md) found three more paths that store a coordinate finer than 0.1 degree, plus a rounding disagreement; coordinator decision: P1 to P3 in one commit, P4 in its own commit, same task. P1 networkStuff.ino: netConnectUrl() printed the whole URL on a DNS failure (the weather URL carries latitude and longitude at 4 decimals); it now prints the host only (new shared helper netUrlHostSpan). P2 localRecording.h: diagTopicIsLocation() tested the last topic segment only, so .../sat/weather_lat/set, a trailing slash or sat//weather_lat were recorded unrounded; it now also rounds when any segment equals weather_lat or weather_lon (case-insensitive, like the dispatcher), and a node or room segment that merely ends in lat or lon stays untouched. P3 settingStuff.ino: clampSettingFloat() printed the posted text and the CURRENT value at 2 decimals when a non-finite value is posted (REST has no numeric check); the line names neither now.

Correction to an earlier note: when the token encoder cannot store a printf value exactly (flt() false), the line is NOT dropped; the printed text is stored at the format's own precision (RemoteTelemetryDevice.h lines 575-577). Coordinate arguments are promoted floats, so this does not fire for them today.

Evidence P1 to P3 (host, real function text cut out of the firmware files and compiled; each is red on the code before this commit and green after): tests/test_net_connecturl_dns_line.py (old: 3 failures, the line shows the query; new: 5 of 5 OK), tests/test_diag_topic_location_segments.py (old: 4 failures, payload 10.1234 unrounded on extra-segment, trailing-slash and mixed-case topics; new: 6 of 6 OK), tests/test_clamp_setting_float_line.py (old: 3 failures, line reads 'keeping 52.05'; new: 5 of 5 OK). Neighbours green: location_leak 21, privacy_sample 3, bridge_mute_real 9, one_recorder 4, no_hostbyname rc 0. python evaluate.py --quick: 104 passed, 0 warnings, 0 failed, exit 0. Raw outputs in OTGW-poc-dev-evidence/2026-12-12/locleak/ (p1/p2/p3 red and green, evaluate_quick_p1p3.txt). Not verified: the real DebugTf macro chain and the recorder behind it, the dispatcher and updateSetting around these pieces, any unit.

2026-12-12 P4 (one rounding rule for a location in every recorded output), own commit: the text paths (EV_MQTT_PUB, EV_SETTING snapshot, settings echo) round the decimal text with diagRoundTenth, half away from zero; a debug line that hands the raw float32 to printf %.1f was rounded by the token encoder with rint, half to even. For UI values that end in 5 at the second decimal (52.05 is the float32 52.0499992) the two differ by 0.1 degree, and a disagreeing pair pins the location to exactly x.x5. New helper diagLocationTenth(float) in localRecording.h (print at 4 decimals, diagRoundTenth, parse back; minus zero gone; NaN and infinity pass through), used by the two SATweather.ino lines that print the weather location (338 and 395). The encoder rounding of the first fix stays as backstop.

P4 evidence (host): over the whole 2-decimal UI grid (54,002 values, latitude -90..90 and longitude -180..180) the harness runs the real encoder and the real diagRoundTenth. On the tree from before P4 (ae6f58167, harness built as that code): 2708 of 54002 values record another 0.1 degree value than the text rule, of which 2700 are rounding differences (the architect's emulation and mine, 2,700 of 54,002, re-run first) and 8 only differ in the sign of zero (-0.01 to -0.04 as latitude and longitude, a minus zero in the record). With the helper: 0 of 54002, and the UI text and the 4-decimal publish text agree on every value. Also green: 52.05 gives 52.1, -52.05 gives -52.1, 52.0449 gives 52.0, -0.04 gives +0.0, NaN and infinity pass through. tests/test_remote_telemetry_location_leak.py: 7 failures on the old tree, 32 of 32 OK on the fix; a source-text scan checks that every debug statement that names a location float goes through diagLocationTenth (SATweather.ino cannot be compiled on the host; the real lines are seen on the bench, the Weather: fetching line). Privacy sample: 3 of 3 OK; its model of line 338 was wrong (Debugf has no line prefix, so on the device it is raw text at the printed precision, not a token line); now modelled as raw, with a separate backstop line that keeps the encoder-precision mutant meaningful. evaluate.py --quick: 104 passed, 0 warnings, 0 failed. Not verified: the real SATweather lines on a unit; the newlib %.1f tie rule on the ESP32 (the helper does not depend on it: it prints at 4 decimals, where a 2-decimal value has no tie). P7 (the length of the zero-padded text path leaks the half cell around 0, 10 and 100) and P6 (suffixes latitude and longitude) are not in this commit; the coordinator left them out.
<!-- SECTION:NOTES:END -->

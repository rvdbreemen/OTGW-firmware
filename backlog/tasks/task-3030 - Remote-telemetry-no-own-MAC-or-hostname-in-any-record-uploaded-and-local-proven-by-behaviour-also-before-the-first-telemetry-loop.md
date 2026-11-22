---
id: TASK-3030
title: >-
  Remote telemetry: no own MAC or hostname in any record (uploaded and local),
  proven by behaviour, also before the first telemetry loop
status: Done
assignee:
  - '@claude'
created_date: '2026-11-22T07:10:00Z'
updated_date: '2026-11-22T09:15:00Z'
labels:
  - remote-telemetry
  - privacy
  - lane-blocker
dependencies: []
priority: high
ordinal: 1129000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
otgw-bench-tester, .63 soak end of 464a188 (OTGW-field-data/bench-63/2026-11-22_464a188-soak-end/privacy-counts.txt): the decoded recording holds the own MAC as 12 hex twice (header device uid otgw-<MAC12>, setting MQTTuniqueid) and the custom hostname 122 times (121 mqtt_pub of otgw-firmware/hostname, 1 setting). Upload and local download carry the same records (ADR-268), so this reached PocketBase. Robert 2026-11-21: no IP, MAC, SSID, BSSID, name or e-mail in PocketBase. The lane since 464a188 (1505fb83d, bbb803c5d) changed the uid to the telemetry ID, redacts settings strictly and scrubs MAC hex + hostname, but (a) remoteTelemetryHost is only filled in the first remoteTelemetryLoop(), so records made before it are not scrubbed for the hostname, and (b) tests/test_remote_telemetry_no_addresses.py test_h checks code text only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test runs the REAL remoteTelemetryScrub/diagRedactSetting (RemoteTelemetryDevice.h, localRecording.h) on an MQTT publish of otgw-firmware/hostname, a setting MQTTuniqueid=otgw-<MAC12>, a setting hostname, and a debug line with the MAC lower/upper and the hostname: none of MAC12 (either case) or the hostname remains; red on 464a188
- [x] #2 The MAC and hostname scrub words are set in the recorder init before the first record can be made (not only in the loop); a test shows a record made right after init is scrubbed
- [x] #3 Part 2 on .63: the decoded recording of the fixed image has 0 hits for the own MAC12 (both cases), the hostname, IPv4, SSID and e-mail (09's privacy-counts)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-22 fix: remoteTelemetryScrubWordsInit() sets the own MAC bare hex (lower + upper) and the hostname; remoteTelemetryIdentity() calls it first, inside the recorder init before the task starts and before any record (the loop still follows a hostname change). Test tests/test_remote_telemetry_no_mac_hostname.py compiles the REAL words, init and remoteTelemetryScrub() with the REAL localRecording.h and runs only the init (no telemetry loop): fix OK (Ran 3): topic 'OTGW/value/otgw-************/otgw-firmware/hostname', payload '***********', debug line MAC with colons both cases + bare both cases + IPv4 + hostname all masked, settings MQTTuniqueid and hostname -> 'set'. Red: on dc2cd78 the init does not exist (compile error); a mutant of the fix without the hostname line (= the old state before the first loop) FAILED (failures=2): payload 'kelder-otgw' and the debug line keep the hostname. evaluate.py --quick Passed 96 Failed 0; 8 related telemetry/recording tests green. AC3 waits for part 2 on .63 (decoded recording privacy counts).

2026-11-22 decision Robert 'B' (coordinator, DM 1573973554545037363): the .63/464a188 PocketBase records that hold the MAC and the hostname are NOT deleted now; they stay until the planned PoC data wipe before the release. That wipe is now an explicit AC of TASK-2937 (release prep), including a check afterwards that no record holds a MAC12, the otgw-<MAC12> uid or a bench hostname. Until then no uploads from a unit on a build without TASK-3030 (coordinator).

2026-11-22 Robert 'A' (DM 1573975272397733991, coordinator's reading of an un-referenced answer to the only open question): the hostname stays out of the stream. tests/test_remote_telemetry_no_mac_hostname.py is the guard for that decision (a mutant that keeps the hostname fails); TASK-2937's corrected AC names it.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: tests/test_remote_telemetry_no_mac_hostname.py runs the REAL scrub words, remoteTelemetryScrubWordsInit(), remoteTelemetryScrub() and diagRedactSetting with the real localRecording.h, no telemetry loop: OK (topic MAC12 masked, payload hostname masked, debug line MAC in 4 forms + IPv4 + hostname masked, MQTTuniqueid/hostname 'set'); red: on dc2cd78 the init does not exist, and a mutant without the hostname line FAILED (hostname kept in payload and debug line). AC2: the words are set in remoteTelemetryIdentity() inside the recorder init (f74dba3b4), shown by the same test calling only the init. AC3: bench .63 on 2.0.0-beta.429+b28e005 (OTGW-field-data/bench-63/2026-11-22_b28e005-part2a/, privacy-counts.txt): decoded recording (136 records, 1777 OT frames, 1215 events, 749429 debug bytes, 0 gaps), counts 0 for IPv4, MAC with colons lower/upper, MAC12 lower/upper, otgw-<MAC12>, hostname, SSID, e-mail; header uid = the telemetry ID; 6x mqtt_pub otgw-firmware/hostname with the value masked; settings MQTTuniqueid/NTPhostname/hostname 'set'. Decided by Robert: hostname out (A); the 464a188 records stay until the pre-release wipe (B, AC of TASK-2937).
<!-- SECTION:FINAL_SUMMARY:END -->

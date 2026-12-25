---
id: TASK-3833
title: >-
  Every gateway makes its telemetry id at boot, also without PSRAM and without
  remote telemetry
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-24T21:20:29Z'
updated_date: '2026-12-25T16:44:14Z'
field_updated_at:
  status: '2026-12-25T16:44:14.083Z'
  assignee: '2026-12-24T21:21:28.421Z'
  content: '2026-12-25T16:44:14.083Z'
labels:
  - telemetry
  - registration
milestone: 2.0.0
dependencies: []
references:
  - ADR-302
priority: high
ordinal: 3789000
workflow_history:
  - at: '2026-12-24T21:20:30Z'
    status: To Do
  - at: '2026-12-24T22:06:21Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T16:41:59Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6]}
  - at: '2026-12-25T16:44:14Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert ordered this for the registration in 2.0.0 (typed in the coordinator session, 2026-12-24 22:19): "Ja maak het ID altijd aan. Ongeacht of remote telemetry gebruikt gaat worden." And at 22:15: "Er moet wel gewerkt worden met dezelfde remote telemetry id. Die is uniek en niet herleidbaar."
Today the id is made in remoteTelemetryIdentity() (RemoteTelemetryDevice.h:2309 on dev), which runs only when remote telemetry or a local recording starts, or when the user asks for a new id. Without PSRAM neither starts, so an OTGW32 without PSRAM never has an id (found by otgw-architect by reading, not run).

TASK-3834 and TASK-3835 are reserved for the registration step and the server side; their text follows with the design.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a boot every gateway reports a telemetry id of 10 characters over REST, also a board without PSRAM and a gateway where remote telemetry was never used
- [x] #2 A gateway that already has an id keeps the same id after the update and after a restart
- [x] #3 Making the id does not start remote telemetry or a recording, allocates no recording buffer, opens no connection, and does not create or change the login secret or the opt-in state
- [x] #4 The login secret of remote telemetry is never in a REST answer, on MQTT or in the debug text
- [x] #5 When the store (NVS) cannot be read or written, the gateway starts normally and reports an empty id; it does not make a different id at every boot
- [x] #6 The host test is red on the code before the change and green after it. Bench: a board without PSRAM (.76) shows the id and shows the same id after a restart; .63 keeps the id it has. Compare only as equal or not equal; the id itself is not written down
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Test first: the real functions cut from the source against a store that can fail; red on the old code. 2. Split remoteTelemetryIdentity(): remoteTelemetryMakeId() makes only the id, remoteTelemetrySetup() calls it at every boot before the opt-in. 3. Repair the two failure cases (store cannot be written, new id that cannot be stored). 4. Guide, API text, changelog. 5. Build with a slot, then bench on .76 and .63.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Read by otgw-docs in RemoteTelemetryDevice.h on dev (e0279b913), not run: remoteTelemetryIdentity() is called at two places, the start of the recorder and the reset of the id. The same function also makes the login secret, so AC3 needs the two parts split. It does not check whether prefs.putBytes() has stored the random value: when that write fails, the next boot makes another id, which AC5 forbids. The id is the first 50 bits of SHA-256 over the MAC address and that random value; a full erase of the flash gives a new id.

Owner otgw-heap, build beta.873 (the coordinator, 2026-12-24 22:21).

2026-12-24 22:49 (otgw-heap): code in beta.873. tests/test_remote_telemetry_id_at_boot_3833.py: 6 of 9 fail on the code before the change, 9 of 9 pass after it, none skipped. The five existing tests around the id pass (3, 1, 3, 4 and 2 tests). Host tests with stand-ins for the store and the hash; not run on a unit, not built yet.

Store: the salt is read with nvs_get_blob, because Preferences gives the same answer for 'no salt yet' and 'cannot be read'. No salt yet: make it and store it. Any other error, or a salt that cannot be stored: empty id. Before, a salt that could not be stored gave another id at every boot.

New id on request: the id and the login secret both change. When the old salt cannot be removed, the old id and its secret both stay. Login secret (AC4), by reading: remoteTelemetrySecret is used only in the login and enrolment bodies to the collection point and in RemoteTelemetryDevice.h itself, not in REST, MQTT or debug text.

Random source: at the end of setup() the radio normally runs, and then Espressif guarantees true random numbers. On a gateway with only a cable the radio may be off; then the source is start noise plus the second source that is always on, without that guarantee. Accepted: the salt makes the id unique and not traceable, it is no password.

For the web page (not in this change): rtel.id_none says 'it appears after the first time you turn this on', which is no longer true; proposal 'not available: the gateway could not save it', hidden until the first health answer. A board without PSRAM has no telemetry card, so its id needs a row on the registration page.

2026-12-25 otgw-bench-63, unit .63 (Original OTGW with S3 module), 2.0.0-beta.883+240132f, files in OTGW-field-data/bench-63/883/: PASS. Id equal after the update and after one more restart, telemetry switch and "asked" unchanged. File: id3833.out.

2026-12-25 otgw-bench-tester, unit .76 (OTGW32 without PSRAM), 2.0.0-beta.883+240132f, files in OTGW-field-data/bench-76/2026-12-25/883/: PASS. The id was empty on 2.0.0-beta.861; after the update it has 10 characters, and it is equal after each of two restarts. The telemetry switch and "asked" did not change. No line about a failed id, an upload or a recording in 1366 telnet lines. Limit: telnet connects only after the start, so lines of the first seconds can be missed.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: 507f589e1, made as 2.0.0-beta.873.

2026-12-25 (otgw-heap), criterion 4: new test tests/test_remote_telemetry_secret_stays_private_3833.py, 7 of 7 pass on 342db73a6. It runs the real login and write functions on 7 server answers, plants leaks that must be found, and checks a list of the only places that may use the secret. The four other tests around the id pass too (17 tests). A search over the files of .63 on 2.0.0-beta.883, with telemetry on, found no text in the form of the secret in settings, device info, MQTT or telnet. Files: OTGW-field-data/_evidence/task-3833/.

2026-12-25 otgw-docs, evidence opened and read back. Asked by otgw-heap, 17:39. Change 507f589e1, public in 2.0.0-beta.883. Host tests on the source of beta.895: 24 tests in 5 files, all pass (OTGW-field-data/_evidence/task-3833/host-tests.txt); I read the output and did not run them again.
#1: .76 (OTGW32 without PSRAM, telemetry never on) had an empty id on beta.861 and 10 characters after the update to 883 (bench-76/2026-12-25/883/flash883.out).
#2: .63 has the same id after the update and one restart (bench-63/883/id3833.out); .76 has the same id after each of two restarts.
#3: host tests: making the id starts nothing, makes no secret and may call only the functions on a fixed list. On .76 the switch and "asked" did not change, and 1366 telnet lines hold nothing about telemetry.
#4: tests/test_remote_telemetry_secret_stays_private_3833.py, on dev in 097c0776d, 7 of 7; planted leaks are found.
#5: host tests only: when the store cannot be written, opened or read, the id is empty.
#6: 6 of 9 tests fail on the code before the change (note of 2026-12-24 22:49), 10 of 10 pass now; both bench units as above.
Limits: #5 was not seen on a unit. Telnet connects after the start, so lines of the first seconds can be missed. Not tested on a unit: a board with PSRAM where telemetry is off, a crash dump, a start with only a cable and no radio.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Every gateway makes its telemetry ID at its first boot and keeps it, also without PSRAM and without remote telemetry. Change 507f589e1, public in 2.0.0-beta.883. Done on the word of the coordinator, 2026-12-25 17:44.
#1: .76 (OTGW32 without PSRAM, telemetry never on) went from an empty ID on beta.861 to 10 characters on beta.883.
#2: same ID after the update and after restarts, on .63 and .76.
#3: host tests, and on .76 the telemetry switch did not change.
#4: tests/test_remote_telemetry_secret_stays_private_3833.py, 7 of 7, on dev in 097c0776d.
#5: host tests.
#6: 6 of 9 tests fail on the code before the change, 10 of 10 pass now.
Host tests: OTGW-field-data/_evidence/task-3833/host-tests.txt, 24 tests in 5 files on the source of beta.895. The task has no Definition of Done list.
Limits: #5, a store that cannot be read or written, is shown by host tests only; no unit had a broken store. A board with PSRAM where telemetry is off was not tested on a unit.
<!-- SECTION:FINAL_SUMMARY:END -->

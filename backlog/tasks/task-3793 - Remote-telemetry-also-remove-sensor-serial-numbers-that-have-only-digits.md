---
id: TASK-3793
title: 'Remote telemetry: also remove sensor serial numbers that have only digits'
status: Done
assignee:
  - '@otgw-dev'
created_date: '2026-12-23T23:50:53Z'
updated_date: '2026-12-25T18:05:27Z'
field_updated_at:
  status: '2026-12-25T18:05:27.774Z'
  content: '2026-12-25T18:05:27.774Z'
labels:
  - remote-telemetry
  - privacy
milestone: 2.0.0
dependencies: []
references:
  - TASK-3280
priority: medium
ordinal: 3749000
workflow_history:
  - at: '2026-12-23T23:50:55Z'
    status: To Do
  - at: '2026-12-24T20:28:42Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T15:45:31Z'
    checked: {ac: [2, 3, 4, 5, 6]}
  - at: '2026-12-25T17:25:49Z'
    from: In Progress
    status: In Review
    checked: {ac: [1]}
  - at: '2026-12-25T18:05:27Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The consent text says that the serial numbers of connected sensors are removed from the diagnostic text (dlg_masked, data/v2.js:241). The filter removes a number of 12 or 16 hexadecimal characters only when it holds at least one letter a to f (diagScrubBareHex, localRecording.h:265). A number with only digits stays readable. Seen on 2026-12-24 with an invented line through the real filter on the computer, not on a gateway.

Robert, interactive 2026-12-24 (2026-12-23 23:26 UTC, otgw-architect session): "Ja, in 2.0.0 (Recommended)".

The letter was required on purpose, so that a counter or a time stamp of that length stays readable. Choose the smallest solution that keeps those: for example mask the known sensor addresses, instead of every number of 12 or 16 digits.

The consent text does not change, so its version stays 1 and nobody is asked again. ADR-385 names this gap.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real filter code: a sensor address of 12 and of 16 characters with only digits is removed from a diagnostic line, an MQTT topic and an MQTT value. Red on the old code, green on the fix.
- [x] #2 Host test: a counter and a time stamp with 12, 13 and 16 digits that are not a sensor address stay readable.
- [x] #3 The existing tests of the filter and the consent text pass, and CONSENT_VER_CURRENT stays 1.
- [x] #4 docs/telemetry/field-list.md says what the filter does after the change.
- [x] #5 scripts/check_static_ram.py passes: static internal RAM is at most 241843 B and not above the baseline in force at that moment.
- [x] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Wired sensors: 16 digits are removed when the first byte is a sensor family code (10, 22, 28, 3B, 42) and the last byte is the Dallas CRC8 of the first seven. DallasTemperature::getAddress returns only addresses with a right CRC (validAddress). No list is used, so a sensor that is no longer connected is covered too.

Bluetooth sensors: 12 digits have no checksum. They are removed when the address is in the settings (the pinned sensor and the 8 list slots), also without colons.

A Bluetooth sensor that was seen earlier and is gone from the list: written with colons its address is always removed. Without colons and with only digits it stays readable. The gateway writes that form in its own topics and discovery messages, built from a list slot, and satBLERosterForget() sends the clean-up messages before it empties the slot. So by reading I found no message of the gateway itself with that form after the removal; text that somebody else sends to the gateway can still hold it. A test records this limit.

Text already recorded is not changed later: the filter runs when a line is recorded.

A 16 digit number that is no sensor is removed by chance when it starts with a family code and has the right last two digits, about 1 in 256 of the numbers that start that way.

No new static RAM by design (the filter reads the settings, no copies). To be measured at the build. Stack: 9 more pointers (36 B) in each of the three functions that hold the word list.

Library search: no library was looked for; the CRC8 is 8 lines, and OneWire::crc8 cannot be used in this header because the host tests compile it without Arduino.

Tests of the filter change, 2026-12-24: 17 test files are green. 7 of them ran on the base of the RC3 train (among them test_remote_telemetry_digit_serials_3793.py, 9 tests, and test_remote_telemetry_location_leak.py, 44 tests), the other 10 on the older base b5e5f3d4a. evaluate.py --quick 0 failed on beta.856. Two files, location_leak and ram_text_real, first did not compile: their stubs did not know the Bluetooth settings that the filter reads now. The full test run has to follow with the build.

Second read by otgw-architect: the settings SATsensorarea0 to 3 hold the serial number of a room sensor. With only digits it passed as a plain number and was sent, on every change and in the daily copy of the settings. Now the word sensorarea is in the list of secret setting names, so these four send only set or empty. SATblemac and SATblemac0 to 7 were already covered.

Test of the repair, 2026-12-24: test_remote_telemetry_digit_serials_3793.py, 11 tests, green. It runs the real remoteTelemetryEvSetting(); the variant without the new word sends the number again. The other filter tests have not run again after the repair; they follow after the RC3 test run.

Known limits, in docs/telemetry/field-list.md: the short sensor name of 8 or 9 characters of the legacy topic format, and a name of only digits that a user gives to a Bluetooth sensor.

On dev in the merge 291a85ceb (2026-12-24), change of beta.856. The alpha zip is in #alpha-testing, message 1585755486538432614.

2026-12-25 otgw-docs, evidence opened and read back. Full test run of 2.0.0-beta.883 (OTGW-field-data/_evidence/cand-883/) and OTGW-field-data/_evidence/triage-1413/.
#2: tests/test_remote_telemetry_digit_serials_3793.py, 11 of 11: counters and time stamps of 12, 13 and 16 digits stay readable. Known limit, in the notes above: about 1 in 256 of the 16 digit numbers that start with a family code is removed by chance.
#3: test_remote_telemetry_location_leak.py 44 of 44, consent_scrub_drift 6, consent_wiring 4, settings_switch_consent 5 and the page test of the consent text 13 are green. CONSENT_VER_CURRENT is 1.
#4: docs/telemetry/field-list.md, section 3, in the rows on MAC addresses, on host names and on secret names.
#5: check_static_ram.py on the image of beta.883: 224248 B, 0 B above the baseline, far below 241843 B. The baseline itself went up after this change: 40 B at beta.861, of which 32 B is padding that came with beta.856 (this task) and beta.860, and 64 B at beta.883, accepted by Robert (interactive, 2026-12-25 00:54).
#6: evaluate.py --quick 0 failed on dev at 99fdedf5e.
#1 stays open: the first run on the old filter did not compile, because a helper of the test was too old. It runs again.

2026-12-25 otgw-docs, evidence opened and read back. #1: tests/test_remote_telemetry_digit_serials_3793.py on the filter from before the change (OTGW-field-data/_evidence/triage-1413/3793_old_src.log, 18:24): 6 of 11 red. The old filter left the addresses of 12 and of 16 digits readable in a diagnostic line, in an MQTT topic and in an MQTT value, and sent the number of a room sensor. On the fix 11 of 11 pass (full test run of beta.883).
One of the six, test_mutants, is red only because the line that it changes is not in the old code; it is not counted as proof.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Remote telemetry now also removes the address of a sensor when it holds only digits. Change of beta.856, public in 2.0.0-beta.883. Done on the word of the coordinator, 2026-12-25 19:05.
#1: tests/test_remote_telemetry_digit_serials_3793.py on the real filter: the code from before the change leaves the addresses of 12 and 16 digits readable in a diagnostic line, an MQTT topic and an MQTT value (OTGW-field-data/_evidence/triage-1413/3793_old_src.log); on the fix 11 of 11 pass.
#2: the same test: counters and time stamps of 12, 13 and 16 digits stay readable.
#3: the tests of the filter and of the consent text pass in the full test run of beta.883; CONSENT_VER_CURRENT is 1.
#4: docs/telemetry/field-list.md, section 3.
#5: check_static_ram.py on beta.883: 224248 B, 0 B above the baseline (limit 241843 B).
#6: evaluate.py --quick 0 failed on dev at 99fdedf5e.
The task has no Definition of Done list.
Known gaps, named in docs/telemetry/field-list.md: the short sensor name of 8 or 9 characters of the legacy topic format, and a name of only digits that a user gives to a Bluetooth sensor.
Limits: about 1 in 256 of the 16 digit numbers that start with a family code is removed by chance. Shown by host tests, not by a recording of a real gateway with such a sensor.
<!-- SECTION:FINAL_SUMMARY:END -->

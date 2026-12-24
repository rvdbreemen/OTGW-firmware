---
id: TASK-3720
title: >-
  Setup network does not appear with a hostname above 14 characters: the WiFi
  name gets longer than 32
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T19:08:11Z'
updated_date: '2026-12-24T09:10:49Z'
field_updated_at:
  status: '2026-12-24T09:10:49.363Z'
  content: '2026-12-24T09:10:49.363Z'
labels:
  - bug
  - wifi
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3686000
workflow_history:
  - at: '2026-12-24T09:10:49Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The setup network does not appear when the gateway has a long hostname. networkStuff.ino (startWiFi) builds the name from the hostname, "-" and the 17 character MAC address. A WiFi name has at most 32 characters, so a hostname above 14 characters gives a name that is too long.

Cause, read in the code, matches the bench: APClass::create() in the Arduino core (AP.cpp:234-235) copies at most 32 bytes of the name but sets ssid_len to the full length. The error code of the WiFi driver was not captured.

Bench on .63, 2026-12-22: with the hostname zaphod-classic-s3 (name of 35 characters) no network was seen; with zaphod63 it appeared at 19:39.

Robert said yes to a fix in 2.0.0 (interactive, shown to the coordinator 20:01): "Ja, in 2.0.0 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test on the real name code is red on the old code with a hostname above 14 characters and green on the fix
- [x] #2 The name is never longer than 32 characters and always ends in the whole MAC address; a hostname of 14 characters or less gives exactly the same name as before
- [x] #3 The user documentation says that only the first 14 characters of a longer hostname are used
- [x] #4 Bench: with a hostname above 14 characters the setup network is visible and opens the setup page
- [x] #5 The build is green, evaluate.py --quick shows no new failure and the WiFi tests pass
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Host test that cuts the name code out of startWiFi() and checks length, MAC and unchanged short names. 2. Limit the hostname part to 14 characters. 3. Documentation. 4. Bench run by the bench-tester. Other places checked: the fallback network OTGW-<last 3 bytes> has a fixed length; the OLED and the debug log show the name that WiFiManager got; the updater network <hostname>-safeboot has the same fault above 23 characters and is reported to the coordinator.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: the first release candidate waits for this task (Robert, DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).

2026-12-23, otgw-dev. In set 1 as beta.756, on top of TASK-3713. The earlier commit 5d5986b0c is not used; the code, the test and the texts are the same.
AC1 and AC2: tests/test_setup_network_name_3720.py on this base: 2 of 2 green; red with the networkStuff.ino of beta.755. zaphod-classic-s3 gave a name of 35 characters on the old code. The network was not seen on a unit yet.
AC3: chapter 2 of the manual in English and Dutch, MANUAL.md, the guide for the triple reset and the C4 page say that only the first 14 characters are used.
OPEN: AC4 (bench) and AC5 (build, evaluate.py --quick and the WiFi tests on the merged set).

2026-12-23, beta.766, found by otgw-architect in the read of beta.756: the debug lines "Config portal SSID" and "SSID" printed the setup network name. For a hostname above 14 characters that name holds only its first 14 characters, and the masking of the recorded debug text looks for the whole hostname, so this part of a private name was no longer masked. Before beta.756 it was. Now startWiFi() prints "Config portal SSID: <hostname>-<MAC>" without the hostname itself, and configModeCallback() does not print the name. Not chosen: a second word in the masking list, because that takes static RAM.

Evidence: test_no_debug_line_prints_the_shortened_hostname in tests/test_setup_network_name_3720.py runs every real debug line of networkStuff.ino that uses the setup network name. On networkStuff.ino of beta.756 (35f425f0f): 3 tests, 1 FAIL ("LINE SSID: zaphod-classic-A4:CF:12:21:B4:F8"). On beta.766: 3 tests OK. Not checked on a unit.

Note, older behaviour, NOT changed: the updater (safeboot/src/main.cpp:206-208) builds "<hostname>-safeboot" without a limit, so with a hostname above 23 characters its own network does not fit in 32 characters either. TASK-3721 handles the updater.

2026-12-23, otgw-dev: in build beta.767+6b74042 (commit 6b7404298): build SUCCESS, evaluate.py --quick 120 checks, 0 failed, 0 warnings. The area tests of set 1 ran on this source (rc1_test.log, 45 files): all green after two repairs in tests only. AC5 ticked: the WiFi and network tests are part of that list, among them test_setup_network_name_3720, test_wifi_boot_nonblocking_3618, test_wifi_deadlink, test_wifi_link_record, test_wifi_skip_portal, test_wifi_strongest_ap, test_wifi_radio_stop_3718 and test_net_switch_model. OPEN: AC4, on the bench in the erase round at a moment that Robert chooses.

Bench 2026-12-23 (bench-tester), AC4: unit 2 (second OTGW32), 2.0.0-beta.767+6b74042, made-up hostname of 24 characters, only WiFi erased. Setup network seen 14:36:49, name 32 characters: first 14 of the hostname plus the whole MAC. Robert 14:40 on the setup page (relayed by the coordinator): 'Nee, de instelpaginga ging vanzelf open'. Unit back on the home network 14:39:30. Afterwards settings equal to before. Ledger 2.0.0-beta.767+6b74042. Seen in the same step: a panic at 14:36:21 during the WiFi erase (/ResetWireless), separate fault, TASK-3759.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The setup network now also appears when the hostname has more than 14 characters. The WiFi name uses the first 14 characters of the hostname plus the whole MAC address, 32 characters at most. First public in 2.0.0-beta.767.

AC1 and AC2: tests/test_setup_network_name_3720.py, red on networkStuff.ino of beta.755 (a name of 35 characters), 3 of 3 green, run again on 2026-12-24.
AC3: chapter 2 of the manual in English and Dutch, MANUAL.md, the guide for the triple reset and the C4 page.
AC4: bench on a second OTGW32, 2.0.0-beta.767+6b74042, hostname of 24 characters: the setup network was seen with a name of 32 characters and the setup page opened by itself. Ledger 2.0.0-beta.767+6b74042, line of 2026-12-23 14:44.
AC5: build of 6b7404298 green, evaluate.py --quick 0 failed, WiFi tests green after two repairs in tests only.

Limits: one unit, one run. Separate faults, not part of this task: the name of the updater's own network (TASK-3721) and the panic while the WiFi settings are erased (TASK-3759). No waiver.
<!-- SECTION:FINAL_SUMMARY:END -->

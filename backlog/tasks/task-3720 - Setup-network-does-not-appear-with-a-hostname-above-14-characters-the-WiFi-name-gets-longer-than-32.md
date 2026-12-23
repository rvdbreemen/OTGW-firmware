---
id: TASK-3720
title: >-
  Setup network does not appear with a hostname above 14 characters: the WiFi
  name gets longer than 32
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T19:08:11Z'
updated_date: '2026-12-23T08:18:37Z'
labels:
  - bug
  - wifi
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3686000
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
- [ ] #4 Bench: with a hostname above 14 characters the setup network is visible and opens the setup page
- [ ] #5 The build is green, evaluate.py --quick shows no new failure and the WiFi tests pass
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
<!-- SECTION:NOTES:END -->

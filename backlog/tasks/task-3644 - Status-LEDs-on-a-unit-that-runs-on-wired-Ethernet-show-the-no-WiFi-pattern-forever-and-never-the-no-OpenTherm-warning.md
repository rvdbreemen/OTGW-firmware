---
id: TASK-3644
title: >-
  Status LEDs on a unit that runs on wired Ethernet show the 'no WiFi' pattern
  forever and never the 'no OpenTherm' warning
status: To Do
assignee: []
created_date: '2026-12-21T14:54:56Z'
updated_date: '2026-12-22T12:09:09Z'
labels:
  - bug
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3635000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Basis: otgw-dev-2's reading at 74f83da2c; the lines below were opened by otgw-docs on origin/dev 2026-12-21. doTaskEvery1s() in OTGW-firmware.ino: 'bool noWiFi = (WiFi.status() != WL_CONNECTED);' (:962) and 'bool noOT = !noWiFi && ((lastOTmsgMs == 0) || ((millis() - lastOTmsgMs) > 10000UL));' (:963-964); when noWiFi, LED2 toggles every second and LED1 is forced off (:966-970). The 500 ms branch in loop() sets 'bool noOT = (WiFi.status() == WL_CONNECTED) && ...' (:1390-1391) before the 2x/s LED2 blink. The comment at :952-955 states the same three patterns. On the wire the WiFi radio is off, so WiFi.status() is never WL_CONNECTED: the unit shows the 1 Hz 'no WiFi' blink for as long as it runs on Ethernet, and the 'no OpenTherm traffic' warning can never show. Existing shims in OTGW-firmware.h: isNetworkUp() (:790, Ethernet or WiFi, and the SoftAP fallback also counts) and isUplinkUp() (:801, Ethernet or a connected WiFi station, the AP fallback does not count, TASK-3617); which one the LEDs follow is the developer's call, isUplinkUp() matches 'no network' best. Effect in the field: a tester read the 1 Hz blink during a hang as 'no OpenTherm connection' (#beta-testing 1584583225496567890, TASK-3628). User docs with the same meanings: docs/manuals/en/ch07-troubleshooting.md:228-230 (and any translated copy). Not found: which physical LED is 'the bottom one' the tester named. The OTGW32 pin block in src/libraries/Platform/src/boards.h:71-73 labels PIN_LED1 (GPIO 2) 'OT Red LED', PIN_LED2 (GPIO 8) 'Status LED' and PIN_LED_GREEN (GPIO 48) 'OT Green LED'; their position on the board is not in the code.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The LED logic in doTaskEvery1s() and the 500 ms branch uses the network-up shim (Ethernet or WiFi) instead of WiFi.status()
- [ ] #2 On a wired unit with no OpenTherm traffic for more than 10 s the no-OpenTherm indication shows; on a wired unit with traffic the LEDs are off
- [ ] #3 A host test runs the real LED decision code: red on the old code (wired unit shows the no-WiFi pattern), green on the fix
- [ ] #4 The LED meanings in the user docs (ch07-troubleshooting and translations) match the code, and name which physical LED each one is
- [ ] #5 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

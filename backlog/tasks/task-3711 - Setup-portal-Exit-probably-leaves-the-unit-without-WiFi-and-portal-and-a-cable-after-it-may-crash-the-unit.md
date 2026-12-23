---
id: TASK-3711
title: >-
  Setup portal: "Exit" probably leaves the unit without WiFi and portal, and a
  cable after it may crash the unit
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T12:29:25Z'
updated_date: '2026-12-23T17:03:18Z'
field_updated_at:
  content: '2026-12-23T17:03:18.667Z'
  status: '2026-12-23T17:03:18.667Z'
labels:
  - bug
  - wifi
  - network
  - needs-maintainer-ok
milestone: 2.0.0
dependencies: []
priority: high
type: bug
ordinal: 3682000
workflow_history:
  - at: '2026-12-23T15:35:41Z'
    checked: {ac: [1, 5]}
  - at: '2026-12-23T17:03:18Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The setup portal (the WiFi network that the unit opens when no WiFi is stored) has an "Exit" button. From reading the code, it probably leaves the unit without WiFi and without portal. Not tried on a unit yet, so the first criterion is a bench check.

What the code shows (f3b0cc6f7, WiFiManager 2.0.17, read by otgw-architect on 2026-12-22):

- Our menu has the button: `wm_menu = {"wifi", "exit"}` in `startWiFi()` (`networkStuff.ino`).
- `handleExit()` sets `abort`. `process()` then closes the portal and returns false.
- `loopWifiPortal()` only acts when `process()` returns true. So `s_wifiPortal` stays set, and `loopWifi()` returns early on every pass: no portal, no WiFi attempt, no access point. Only a restart helps.
- With a cable it is probably worse. When the wire comes up, `loopWifiPortal()` calls `stopConfigPortal()` on the closed portal. The library has reset its web server pointer and calls `server->handleClient()` on it: a null pointer, so a crash and a restart.
- The library keeps the page /exit when the button is gone, and it has no public way to switch it off (`_allowExit` is only a member). So removing the button alone is not enough.

Not known: whether users press it. The portal without a time limit exists since TASK-3618.

Related: TASK-3618, TASK-3709 (the same function, other board).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Bench check on a bench unit without stored WiFi: press Exit in the setup portal and record for 5 minutes whether the portal, the access point and the serial or telnet log still show life. The result is in the notes, also when it does not confirm the reading
- [x] #2 After Exit the unit is reachable again without a power cut: it opens the setup portal again or starts another way in, within a time that the notes name. Host test on the real loopWifiPortal(), red on the old code and green on the new
- [x] #3 A cable that comes up after Exit does not lead to a second stop of a closed portal. Host test on the real function, red on the old code and green on the new
- [x] #4 The normal end of the portal (WiFi saved) and the end by a cable while the portal is open behave as before. The same tests pass on the old and the new code
- [x] #5 The bench check of criterion 1 is repeated on the new build and shows that the unit is reachable again
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: the first release candidate waits for this task (Robert, DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).

2026-12-23, otgw-dev. Repaired in the same commit as TASK-3725 (beta.754).
WHAT EXIT DOES IN THE LIBRARY: handleExit() sets abort; the next process() closes the portal and its access point, frees the web server and returns false (WiFiManager.cpp:829-861, 957-1012). The firmware only looked at a result of true, so it kept calling a closed portal: no portal, no access point, no attempt to connect. A cable after that called stopConfigPortal() again on the freed web server.
FIX: when process() returns false and getConfigPortalActive() is false, loopWifiPortal() deletes the portal and calls startWiFi() as at boot, in the same loop pass. Without a stored network the portal opens again at once. With a stored network it connects, and when that fails the access point opens after 60 s.
AC2: test_exit_opens_the_portal_again and test_exit_after_a_network_was_saved_that_does_not_answer, RED on beta.753, GREEN on the fix. Within 5 s of model time the portal and its access point are open again, also after a second Exit and with the setting "no portal at start" on. On a unit the library itself adds about 3 s of waiting (delay(2000) and delay(1000)).
AC3: test_cable_after_exit, RED on beta.753 (second stop of a closed portal), GREEN on the fix: on the cable, radio off, and in a later outage the access point opens.
AC4: the three tests named test_same_as_before_... pass on the old and the new code: a saved network ends the portal with a restart, a DIYLESS board goes on without a restart, and a cable ends an open portal.
BENCH UNIT for AC1 and AC5: Robert, interactive, 2026-12-23 08:34: "1. Ja 2. Ja". Question 1 was: "Mag de Exit-test van TASK-3711 op .76 in plaats van op .63, tijdens de wisronde die je al hebt goedgekeurd?" The text of the criteria stays as it is; the bench-tester names the unit in the evidence. Question 2 was: "Mag RC1 uitkomen zonder het instelportaal van TASK-3485, als dat daarna wel in 2.0.0 stable komt?"
OPEN: AC1 and AC5, both on the bench.

2026-12-23, otgw-dev: in build beta.767+6b74042 (commit 6b7404298): build SUCCESS, evaluate.py --quick 120 checks, 0 failed, 0 warnings. The area tests of set 1 ran on this source (rc1_test.log, 45 files): all green after two repairs in tests only. OPEN: AC1 and AC5, the Exit test on a unit without stored WiFi. Robert, interactive 08:34, answered "Ja" to running it on the OTGW32 bench unit instead of .63, inside the erase round; he chooses the moment.

Bench 2026-12-23 (bench-tester), on unit 2 and NOT on .63, so AC1 and AC5 stay unticked. Fresh erase. Old (2.0.0-beta.750): after Exit the setup network was gone in 15 forced scans 14:21:45-14:26:35 and on Robert's phone. New (2.0.0-beta.767, app only, no erase): after Exit (at the latest 14:28:40) the network came back and was seen in every scan up to 14:34:01. No network cable.

Text of AC1 changed, 2026-12-23 (bench-tester). Robert, interactive, 16:34, relayed by the coordinator: "Ja, tekst aanpassen (Recommended)". Old text of AC1: "Bench check on .63 without stored WiFi: press Exit in the setup portal and record for 5 minutes whether the portal, the access point and the serial or telnet log still show life. The result is in the notes, also when it does not confirm the reading". Only "on .63" became "on a bench unit". AC5 names no unit and follows AC1, its text is unchanged.

AC1, bench 2026-12-23 on unit 2 (OTGW32, no PSRAM, no network cable), fresh erase, 2.0.0-beta.750+16e6e08. Robert reported "Exit 1 done" at 14:20. Access point: last seen in the laptop scan at 14:21:25, not in 15 forced scans from 14:21:45 to 14:26:35. Portal: Robert's phone no longer showed the network, so the page could not be reached. Serial log: recorded from 14:18 to 14:26, no line after 14:18:12, so no restart and no crash, and no sign of life. This confirms the reading of the code. The scan still listed the network for about 80 s after the report of Exit; the cause was not looked into.

AC5, same unit, 2.0.0-beta.767+6b74042 (app only, no erase). Robert at 14:29: "ja, ik heb op exit gedrukt, en daarna kwam ie weer terug. Dus JA." The scan saw the network in every pass from 14:28:40 to 14:34:01, more than 5 minutes; it runs about every 20 s and missed the short gap after Exit. The portal really worked after Exit: Robert entered the WiFi details in it, the unit restarted at 14:34:29 and came up on the home network. No crash in the serial log between Exit and that restart. The crash at 14:36:21 came later, while the WiFi details were being cleared: TASK-3759, not this task.

Not measured: how many seconds the network is gone after Exit, and Exit with a stored network or with a cable on a real unit (host tests only, AC2 and AC3). Evidence: ledgers 2.0.0-beta.750+16e6e08 (14:28) and 2.0.0-beta.767+6b74042 (14:34); OTGW-field-data/bench-unit2/apscan_exit_old, apscan_exit_new, serial_exit_old and serial_exit_new (.local.log).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
After Exit in the setup portal the unit opens the portal again, or connects when a network is stored. A cable after Exit no longer stops a closed portal a second time. Code: 87e6a3fd3 (beta.754), on dev and in 2.0.0-beta.767.

Evidence per criterion:
- AC1: bench 2026-12-23, unit 2 (OTGW32, no stored WiFi, no cable), old build 2.0.0-beta.750+16e6e08. After Exit the setup network was gone in 15 forced scans over 5 minutes, and the serial log showed no sign of life. This confirms the reading of the code. Ticked by the bench-tester. The words "on .63" became "on a bench unit" with the yes of Robert, interactive 16:34 (quoted in the notes).
- AC2: host tests on the real loopWifiPortal(), test_exit_opens_the_portal_again and test_exit_after_a_network_was_saved_that_does_not_answer in tests/test_net_switch_model.py: red on beta.753, green on the fix. The portal is open again within 5 s of model time.
- AC3: test_cable_after_exit in the same file: red on beta.753 (second stop of a closed portal), green on the fix.
- AC4: the three tests test_same_as_before_... pass on the old and the new code.
- AC5: bench 2026-12-23, same unit, 2.0.0-beta.767+6b74042. After Exit the setup network came back and was seen in every scan for more than 5 minutes; Robert then entered the WiFi details in that portal and the unit came up on the home network. Ticked by the bench-tester. Ledger 2.0.0-beta.767+6b74042.

Not verified on a real unit: Exit with a stored network and Exit with a cable (host tests only, AC2 and AC3), and how many seconds the network is gone after Exit.

Waivers: none. The crash while the WiFi details were cleared (14:36) is a different fault: TASK-3759.
<!-- SECTION:FINAL_SUMMARY:END -->

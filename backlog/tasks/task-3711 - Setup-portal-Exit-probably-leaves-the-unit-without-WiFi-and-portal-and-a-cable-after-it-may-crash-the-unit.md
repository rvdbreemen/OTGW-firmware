---
id: TASK-3711
title: >-
  Setup portal: "Exit" probably leaves the unit without WiFi and portal, and a
  cable after it may crash the unit
status: To Do
assignee: []
created_date: '2026-12-22T12:29:25Z'
updated_date: '2026-12-23T07:23:35Z'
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
- [ ] #1 Bench check on .63 without stored WiFi: press Exit in the setup portal and record for 5 minutes whether the portal, the access point and the serial or telnet log still show life. The result is in the notes, also when it does not confirm the reading
- [ ] #2 After Exit the unit is reachable again without a power cut: it opens the setup portal again or starts another way in, within a time that the notes name. Host test on the real loopWifiPortal(), red on the old code and green on the new
- [ ] #3 A cable that comes up after Exit does not lead to a second stop of a closed portal. Host test on the real function, red on the old code and green on the new
- [ ] #4 The normal end of the portal (WiFi saved) and the end by a cable while the portal is open behave as before. The same tests pass on the old and the new code
- [ ] #5 The bench check of criterion 1 is repeated on the new build and shows that the unit is reachable again
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: the first release candidate waits for this task (Robert, DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).
<!-- SECTION:NOTES:END -->

---
id: TASK-3338
title: >-
  OTGW32: the web UI does not show a working Ethernet link (AP Mode flag kept
  after the switch to Ethernet, no link or address on the settings page, header
  tooltip reads the Wi-Fi addressing mode)
status: To Do
assignee: []
created_date: '2026-12-09T22:28:53Z'
updated_date: '2026-12-22T12:01:53Z'
labels:
  - bug
  - webui
  - network
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1299000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bug, three causes in one area, found while answering tester Tim (tjfs, beta.580): 'the ethernet works (if wifi is configured!) but the settings page doesn't reflect this'. Code read on origin/dev 56548a581, not run on hardware.

1. AP Mode after the switch: after a boot in AP fallback (WiFi saved but unreachable, networkStuff.ino:432-446, state.net.bAPFallback set at :513) a cable makes switchToEthernet() take over (Ethernet.ino:96-117), which powers WiFi off but never clears state.net.bAPFallback (no bAPFallback in Ethernet.ino); stopAPFallback() (networkStuff.ino:524-531) runs only from loopWifi, which returns early on NET_ETHERNET. device/info tests bAPFallback BEFORE NET_ETHERNET (restAPI.ino:3652-3658), so REST and the web UI header report ssid=<AP SSID>, 'AP Mode', apfallback=true while the unit runs on Ethernet; the OLED keeps the forced AP page (OLED.ino:620, :649). At boot startNTP() and startMQTT() are skipped on the same flag (OTGW-firmware.ino:547-548, :573-574); switchToEthernet() restarts MQTT (Ethernet.ino:114).
2. The settings page, Network > Ethernet, shows only the configuration keys ethstaticip/ethipaddress/ethgateway/ethsubnet/ethdns (restAPI.ino:4854-4859, v2.js:4720-4724): no link state and no current address, while device/info already carries ethernetpresent, ethernetlink, networkmode (restAPI.ino:3628-3632), ipaddress (:3637) and eth_current_subnet/gateway/dns (:3648-3650). With DHCP the fields show the defaults 0.0.0.0 (Networktypes.h:46-52), which reads as 'Ethernet not set up'. The only toggle there is 'Use static IP' (off = DHCP), which a tester read as an Ethernet on/off switch; no such switch exists.
3. The header connection tooltip takes DHCP/static from wifistaticip also in Ethernet mode (v2.js:2617-2623), so on Ethernet it shows the Wi-Fi addressing mode.

Not in scope: the boot behaviour of an OTGW32 without saved WiFi (Robert's open DM question, options A/B/C); no new setting; no new REST field unless the existing device/info fields cannot serve the page. New UI text goes through t() with EN/NL/DE keys (ADR-219).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After an AP-fallback boot (WiFi saved but unreachable) and an Ethernet takeover, state.net.bAPFallback is false and device/info reports ssid Wired, wifiquality_text Wired and no apfallback=true; a reproduction (host test of the real switch path if it compiles on the host, else a bench run on OTGW32) fails on origin/dev 56548a581 and passes on the fix, both quoted
- [ ] #2 After that takeover the OLED leaves the forced AP page and NTP time gets set over Ethernet (device/info NTP status), shown on the bench on OTGW32
- [ ] #3 The settings page Network > Ethernet group shows the live link state and the current Ethernet IP address (read-only, from the existing device/info fields), with screenshots before and after on desktop and at 375 px using synthetic data
- [ ] #4 In Ethernet mode the header tooltip shows DHCP or static from ethstaticip, not wifistaticip; a web UI test covers both modes
- [ ] #5 The web UI tests (one file per run), python evaluate.py --quick (no new FAIL) and python scripts/run_tests.py are green; a firmware change carries its own prerelease bump; new strings exist in EN, NL and DE
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Note, verified by code read only (architect, 2026-12-09), not an AC: pressing Exit in the WiFi setup portal is logged as a portal timeout. WiFiManager 2.0.17 handleExit() sets abort = true (WiFiManager.cpp:2320-2332); the portal loop returns portalAbortResult, which is false like portalTimeoutResult (WiFiManager.cpp:787-792, WiFiManager.h:776-778); startWiFi() then stores 'WiFi: config portal timeout' as reboot reason and restarts (networkStuff.ino:447-453). Only the logged reason is wrong; the restart itself is part of Robert's open boot question.

Robert 2026-12-10, interactive 23:04: '3339 gating, 3338/3341/3342 niet'. This task is a Known issue for 2.0.0 stable, not a gate (class waivable, TASK-1740 plan table 2.4); it stays in the 2.0.0 milestone until Robert says otherwise.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

---
id: TASK-3629
title: >-
  Ethernet DHCP DNS stays 0.0.0.0 when WiFi or the AP fallback starts before
  Ethernet at boot (no NTP, no weather, SAT outside_temp_missing)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T09:41:05Z'
updated_date: '2026-12-21T10:44:21Z'
labels:
  - bug
  - ethernet
  - network
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3622000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester report with capture 2026-12-21, fw 642: after a power cycle the OTGW32 gets an Ethernet DHCP address but eth_current_dns stays 0.0.0.0, so open-meteo DNS fails, NTP never syncs (time 2106) and SAT hands the boiler back with outside_temp_missing; the day before it recovered by itself after about 45 min (lease renewal is the likely trigger, not verified). The faulty boot itself is not in the capture (the capture window shows eth_current_dns set). Boot order in code: setup() calls startWiFi() first (OTGW-firmware.ino:403 at cac1f86, :600 on dev), which sets WiFi.mode(WIFI_STA) (networkStuff.ino:295 at cac1f86), applies WiFi.config(ip,gw,sn,dns1,dns2) for static WiFi (:317) and with stored but unreachable WiFi starts startAPFallback() (:436, WIFI_AP_STA + softAP at :515/:519). Only after that initEthernet() runs (OTGW-firmware.ino:587 at cac1f86, :676 on dev): DHCP with 1000 ms timeout (Ethernet.ino:154), retried every 5 s with 2000 ms by loopEthernet() (Ethernet.ino:191-196); switchToEthernet() then does WiFi.disconnect() and WIFI_OFF (Ethernet.ino:96-117). eth_current_dns is Ethernet.dnsServerIP() (restAPI.ino:3711 on dev; EthernetESP32 1.0.2 Ethernet.cpp:156). Inference, not verified (Arduino core / IDF source not checked): lwIP keeps one global DNS table and the ETH lease does not set it while STA/AP holds the default route; after WIFI_OFF DNS stays 0.0.0.0 until the next renewal. ADR-363 (Proposed, wired Ethernet first at every boot) would reverse the order; TASK-3339 U1/U2 prepare it (OTGW-firmware.ino:291 on dev). Owner: none yet; the OTGW32 bench slot is with otgw-dev, busy with epic 3622. No code before Robert decides on ADR-363.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Bench reproduction on dev: OTGW32 with stored but unreachable WiFi, Ethernet cable in, power cycle; /api/v2/device/info eth_current_dns reads 0.0.0.0 (red)
- [ ] #2 With the fix (DNS re-applied after switchToEthernet, or the ADR-363 wired-first path) the same reproduction reads the DHCP DNS and NTP syncs (green)
- [ ] #3 Root cause named with a citation in the Arduino core or ESP-IDF source, or labelled as unverified
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Tester feedback 2026-12-21 10:48 (fw 2.0.0-beta.686): one power cycle, DNS present at once, the clock and NTP right when telnet connected, SAT did not pause. FACT for that boot only. One boot is one draw, not proof: 686 carries TASK-3618 (non-blocking boot), which changes the timing the mechanism depends on (switchToEthernet() WiFi.disconnect() with auto-reconnect on, the reconnect's config() wipes the global lwIP DNS slots, esp_netif_lwip.c:1586-1597), so the race may now fall the other way. Priority lowered from high to medium on the coordinator's word (2026-12-21) for that reason. More power cycles on 686 go through Robert's chat with the tester, not from this lane.

Plan accepted by the coordinator 2026-12-21: A) cache the Ethernet DNS after DHCP and restore it in loopEthernet() when dnsIP(0) is 0.0.0.0 in Ethernet mode; C) setAutoReconnect(false) before the disconnect / WIFI_OFF in switchToEthernet(). B (DNS-per-netif sdkconfig) left out. Labelled limit: the host stub models the chain from the source reading and does not prove the real chain; real proof = a cabled unit with stored but unreachable WiFi after a power cycle (tester + field row TASK-3482). Hot-plug and the U5 return to the wire still reach the path, so A+C stay worthwhile after the 686 result.
<!-- SECTION:NOTES:END -->

---
id: TASK-3629
title: >-
  Ethernet DHCP DNS stays 0.0.0.0 when WiFi or the AP fallback starts before
  Ethernet at boot (no NTP, no weather, SAT outside_temp_missing)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T09:41:05Z'
updated_date: '2026-12-21T11:08:25Z'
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
- [x] #3 Root cause named with a citation in the Arduino core or ESP-IDF source, or labelled as unverified
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Tester feedback 2026-12-21 10:48 (fw 2.0.0-beta.686): one power cycle, DNS present at once, the clock and NTP right when telnet connected, SAT did not pause. FACT for that boot only. One boot is one draw, not proof: 686 carries TASK-3618 (non-blocking boot), which changes the timing the mechanism depends on (switchToEthernet() WiFi.disconnect() with auto-reconnect on, the reconnect's config() wipes the global lwIP DNS slots, esp_netif_lwip.c:1586-1597), so the race may now fall the other way. Priority lowered from high to medium on the coordinator's word (2026-12-21) for that reason. More power cycles on 686 go through Robert's chat with the tester, not from this lane.

Plan accepted by the coordinator 2026-12-21: A) cache the Ethernet DNS after DHCP and restore it in loopEthernet() when dnsIP(0) is 0.0.0.0 in Ethernet mode; C) setAutoReconnect(false) before the disconnect / WIFI_OFF in switchToEthernet(). B (DNS-per-netif sdkconfig) left out. Labelled limit: the host stub models the chain from the source reading and does not prove the real chain; real proof = a cabled unit with stored but unreachable WiFi after a power cycle (tester + field row TASK-3482). Hot-plug and the U5 return to the wire still reach the path, so A+C stay worthwhile after the 686 result.

Fix 2026-12-21 (Ethernet.ino, beta.695): C) switchToEthernet() calls WiFi.setAutoReconnect(false) before WiFi.disconnect() (switchToWiFi() already turns it on again); A) ethDnsRemember() keeps the Ethernet DNS server while it is set (at the switch and every loopEthernet() pass, so a renewal with another server replaces it), ethDnsRestoreIfLost() writes it back with Ethernet.setDnsServerIP() when the table reads 0.0.0.0, at most 5 s later (the loopEthernet timer); switchToWiFi() forgets it. The two new lines sit before wifiLinkMarkSelf() so the TASK-1446 source gate (mark right before the disconnect) holds unchanged.

Evidence, host only (tests/test_eth_dns_kept_3629.py, cuts the real switchToEthernet(), switchToWiFi(), loopEthernet() and the two helpers out of Ethernet.ino). OLD (parent Ethernet.ino via OTGW_ETH_INO): FAILED (failures=6), line 'race_pending=1 race_dns_kept=0 wipe_restored=0 wipe_sets=0 renew_restored=0 ...'. FIX: Ran 9 tests OK (MSVC) and Ran 9 OK (WSL g++), line 'race_pending=0 race_dns_kept=1 wipe_restored=1 wipe_sets=1 renew_restored=1 steady_sets=0 none_sets=0 none_dns0=1 wifi_back=1 wifi_autoreconnect=1 forgot_sets=0'. Two mutants inside the test (no setAutoReconnect(false); no restore call in the loop) each turn their check red. Area: pytest over the 11 test files that name Ethernet: 154 passed, 4 errors (the known MSVC '__atomic_exchange_n' of the 3617 harness; WSL g++ Ran 13 OK), 1 failed = the TASK-1446 gate, fixed by the line order above, then test_wifi_link_record + 3629 + 3630: 27 passed. One test edit while writing: scenario 5 inherited the remembered server of scenario 4 (a static in the cut code), now emptied through the real switchToWiFi().

LIMIT (labelled): the host stub MODELS the chain from the source reading (a disconnect with auto-reconnect on leads to a reconnect whose config() clears the one lwIP DNS table); it proves the firmware code reacts to that model, not that the chip follows it. AC1 and AC2 (the reproduction on a cabled OTGW32 with stored unreachable WiFi, red on old and green on the fix) are NOT done: no cabled bench unit (waived by Robert for cable work, 2026-12-16), so they go to the tester and field row TASK-3482. Not built yet: the build slot is held for the release.

AC3 root cause, with citations (Arduino-esp32 3.3.5, IDF 5.5 9bb7aa84fe, read 2026-12-21): lwIP has one global DNS table; dhcp.c:800-815 sets it on every ACK (a renewal rewrites it, :1934-1938); esp_netif_lwip.c:1586-1597 dns_clear_servers(true) clears slots 0 and 1 globally, called from dhcpc_start (:1619) and set_ip_info (:1987); CONFIG_ESP_NETIF_SET_DNS_PER_DEFAULT_NETIF is off (sdkconfig 2140), so a default-netif switch restores nothing; STAClass::connect() and the auto-reconnect (STA.cpp:340, :161-165) call NetworkInterface::config() (NetworkInterface.cpp:515-541), which clears DNS; dnsIP(n) (:710-716) reads the global slot. That THIS chain caused the tester's 0.0.0.0 is an inference from the source, labelled unverified on hardware.
<!-- SECTION:NOTES:END -->

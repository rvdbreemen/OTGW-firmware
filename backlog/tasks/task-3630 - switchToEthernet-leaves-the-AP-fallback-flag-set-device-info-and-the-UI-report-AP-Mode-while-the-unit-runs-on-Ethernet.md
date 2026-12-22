---
id: TASK-3630
title: >-
  switchToEthernet() leaves the AP fallback flag set: device/info and the UI
  report AP Mode while the unit runs on Ethernet
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T09:42:11Z'
updated_date: '2026-12-21T09:56:40Z'
labels:
  - bug
  - ethernet
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3623000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester capture 2026-12-21, fw 642: every device/info snapshot during a healthy Ethernet run reports wifiquality_text 'AP Mode' (and the AP ssid branch) with networkmode Ethernet. switchToEthernet() (Ethernet.ino:96-117) sets WIFI_OFF but does not clear state.net.bAPFallback / sAPSSID that startAPFallback() set at boot (networkStuff.ino:505-521 at cac1f86); restAPI.ino (AP branch, :3776 at cac1f86) reports AP Mode while the flag is set. On dev isUplinkUp() returns true for NET_ETHERNET (TASK-3617), so MQTT and WS are not affected; only the reported state is wrong.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test: after startAPFallback() then switchToEthernet() the AP flag and ssid are cleared (red on current code, green on the fix)
- [ ] #2 device/info on an Ethernet unit no longer reports AP Mode after a boot that started the AP fallback
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Clear state.net.bAPFallback and sAPSSID in switchToEthernet() right after WiFi.mode(WIFI_OFF) (the SoftAP is down with the radio). Red/green host test on the real switchToEthernet() body (tests/test_eth_switch_clears_ap_fallback_3630.py), mutant check, area tests (grep switchToEthernet/bAPFallback/sAPSSID/Ethernet.ino in tests/), g++-only tests in WSL. Bench part of AC2 through the coordinator or a field row.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Effect is wider than the label: the flag also drives the OLED AP config page and keepAwake (OLED.ino:624, :653), /api apfallback=true with wifiquality 0 (restAPI.ino:4647) and isNetworkUp() (OTGW-firmware.h:794). An Ethernet unit after an AP-fallback boot therefore showed the AP config screen on the OLED and kept it awake. MQTT/WS were not affected on dev: isUplinkUp() returns true for NET_ETHERNET (TASK-3617).

Evidence AC1 (host, 2026-12-21): python tests/test_eth_switch_clears_ap_fallback_3630.py on 5cb84f88f (old code): FAILED (failures=2), output 'ap=1 ssid=[OTGW-ABCDEF] ... eth=1 link=1 init=1 off=1 mdns=1 mqtt=1 ws=1 pend=1'. With the fix: Ran 3 tests OK. Mutant (sAPSSID clear removed, OTGW_ETH_INO): FAILED (failures=1). Area tests: pytest of test_net_link_loss_services_3617, test_wifi_deadlink, test_wifi_link_record, test_wifi_skip_portal + 3630 on Windows: 97 passed, 4 errors = MSVC host compile of the 3617 harness ('__atomic_exchange_n' not found, GCC builtin, unrelated); the same 3617 file in WSL g++: Ran 13 tests OK; 3630 in WSL: Ran 3 tests OK.
<!-- SECTION:NOTES:END -->

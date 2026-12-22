---
id: TASK-3630
title: >-
  switchToEthernet() leaves the AP fallback flag set: device/info and the UI
  report AP Mode while the unit runs on Ethernet
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T09:42:11Z'
updated_date: '2026-12-22T01:29:56Z'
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

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed on a waiver for AC2: the fix is proven by a host test only and was never seen on a wired unit of ours.

What changed: switchToEthernet() clears state.net.bAPFallback and sAPSSID after WIFI_OFF. Commit b3074bc33, in public betas v2.0.0-beta.694 and v2.0.0-beta.706.

AC1 met: Tests rerun 2026-12-22 on origin/dev c0e1f5017 (src and tests identical). tests/test_eth_switch_clears_ap_fallback_3630.py: Ran 3 OK; the same test on the Ethernet.ino before the fix (b3074bc33~1): FAILED (failures=2), no compile errors.

Waiver AC2 (Robert, interactive 02:11): "Ik heb geen netwerk kabel voor de bench unit otgw32. Dus rond de taken af: TASK-3629, 3630, 3641 en 3649 en laat het van een tester afhangen. Sluit de taken nu gelijk af." for "device/info on an Ethernet unit no longer reports AP Mode after a boot that started the AP fallback"

Source of the waiver: Robert's words, typed in the coordinator's session on 2026-12-22 (laptop clock 02:11), relayed verbatim to otgw-dev-2 by the coordinator.
Risk that stays: never seen on a wired unit of ours; a tester report must show it, from a boot where the AP fallback really started (without that a missing AP Mode proves nothing).
Follow-up: TASK-3482 (field rows).
<!-- SECTION:FINAL_SUMMARY:END -->

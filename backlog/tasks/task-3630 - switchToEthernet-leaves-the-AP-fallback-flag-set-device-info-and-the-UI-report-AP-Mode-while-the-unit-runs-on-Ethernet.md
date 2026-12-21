---
id: TASK-3630
title: >-
  switchToEthernet() leaves the AP fallback flag set: device/info and the UI
  report AP Mode while the unit runs on Ethernet
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T09:42:11Z'
updated_date: '2026-12-21T09:48:37Z'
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
- [ ] #1 Host test: after startAPFallback() then switchToEthernet() the AP flag and ssid are cleared (red on current code, green on the fix)
- [ ] #2 device/info on an Ethernet unit no longer reports AP Mode after a boot that started the AP fallback
<!-- AC:END -->

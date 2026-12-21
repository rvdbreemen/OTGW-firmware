---
id: TASK-3631
title: >-
  /update: warn before the safe-mode jump on an Ethernet unit that safe mode
  only comes up over WiFi or the AP <hostname>-safeboot
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T09:44:32Z'
updated_date: '2026-12-21T09:48:48Z'
labels:
  - bug
  - webui
  - ota
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3624000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester report 2026-12-21, fw 642: /update advanced safe mode does not come back on the Ethernet IP. The safeboot app has no Ethernet driver (safeboot/platformio.ini lib_deps: Update, WebServer, Preferences); it joins the stored WiFi (safeboot/src/main.cpp:197-201, 30 s wait) or opens the AP '<hostname>-safeboot' (main.cpp:204-209). Decision (coordinator, 2026-12-21, Robert informed afterwards): option B for 2.0.0, a UI text before the jump; option A (Ethernet in safeboot) is a separate 2.1.0 task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On a unit with networkmode Ethernet, /update shows before the safe-mode jump: safe mode works over WiFi or the AP <hostname>-safeboot after 30 s, not over Ethernet
- [ ] #2 The text does not appear on a WiFi unit
- [ ] #3 Screenshot of both cases as evidence
<!-- AC:END -->

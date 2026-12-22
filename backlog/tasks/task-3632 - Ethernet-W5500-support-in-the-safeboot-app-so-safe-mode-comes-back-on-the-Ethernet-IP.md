---
id: TASK-3632
title: >-
  Ethernet (W5500) support in the safeboot app so safe mode comes back on the
  Ethernet IP
status: To Do
assignee: []
created_date: '2026-12-21T09:46:22Z'
labels:
  - feature
  - ota
  - ethernet
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 3625000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of the 2.0.0 UI warning task (option B). The safeboot app (safeboot/src/main.cpp:197-209) only knows WiFi STA and its own AP; on an Ethernet unit safe mode never appears on the wired IP. Option A: add EthernetESP32 / W5500 to the safeboot app. Flash cost in the factory partition is not checked. Needs Robert's OK before work starts.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Flash size of the safeboot app with Ethernet measured against the factory partition size
- [ ] #2 Safe mode on an OTGW32 on Ethernet answers on the wired IP (bench)
<!-- AC:END -->

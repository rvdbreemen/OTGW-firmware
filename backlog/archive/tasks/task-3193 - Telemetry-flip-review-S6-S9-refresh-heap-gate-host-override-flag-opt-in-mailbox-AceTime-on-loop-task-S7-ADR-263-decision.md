---
id: TASK-3193
title: >-
  Telemetry flip review S6-S9: refresh heap gate, host override flag, opt-in
  mailbox, AceTime on loop task (S7 = ADR-263 decision)
status: To Do
assignee: []
created_date: '2026-12-02T08:27:00Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1221000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review S6, S8, S9 fixed in 712fdfbfc; S7 is an ADR-263 decision (global mbedTLS allocator also serves the WiFi supplicant).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 heap_gate, host_fixed, acetime_loop, races, optin_state tests OK; S7 decision recorded by Robert or the architect
<!-- AC:END -->

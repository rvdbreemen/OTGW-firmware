---
id: TASK-4007
title: >-
  README hardware support: OTGW32 past v1.0 (display/Ethernet proven); check the
  7-day graph history statement
status: To Do
assignee:
  - '@claude-docs'
created_date: '2026-12-31 14:33'
updated_date: '2026-12-31T14:34:00Z'
labels:
  - docs
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Robert's hardware correction to BlueFlame (2026-12-31, public correction 1588197559577608243): OTGW32 is past v1.0, display and Ethernet proven. README Hardware Support still says 'Version 1.0 is the first production run' and 'Ethernet/OLED not seen on real hardware'; manual ch12 + README say '7 days graph history with PSRAM'. Conflict: graphHistoryStuff.h:19-22 on dev says PSRAM 5046x120s = 7 days, without PSRAM 126x30s = 1 hour (ADR-245); Robert seems to say PSRAM gives no extra graph history (possible LOLIN/OTGW32 confusion). Ask BlueFlame/Robert for clarification FIRST; then correct the docs with the right facts. Owner: Claude-docs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 README Hardware Support and manual ch12 match the proven OTGW32 state.
- [ ] #2 The graph-history statement matches the clarified facts (PSRAM 7 days / no PSRAM 1 hour unless Robert says otherwise).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 14:33 assigned to Claude-docs (light docs; after TASK-4004); first ask BlueFlame/Robert for the graph-history clarification.
<!-- SECTION:NOTES:END -->

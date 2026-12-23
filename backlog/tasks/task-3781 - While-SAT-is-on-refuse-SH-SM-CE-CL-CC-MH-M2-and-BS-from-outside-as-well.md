---
id: TASK-3781
title: While SAT is on, refuse SH, SM, CE, CL, CC, MH, M2 and BS from outside as well
status: To Do
assignee: []
created_date: '2026-12-23T18:32:14Z'
labels:
  - firmware
  - sat
  - mqtt
  - rest
milestone: 2.0.0
dependencies: []
priority: high
type: enhancement
ordinal: 3740000
workflow_history:
  - at: '2026-12-23T18:34:15Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:10: "Ja, weigeren. En NEE, het gaat niet langs Sergeant D." 19:25, on the list: "Alle acht, ook SH (Recommended)". Extends TASK-1695 (CS, CH, MM, C2, H2, TT, TC) and changes its part that SH= stays free. Free: HW, SW, BW, MW, OT, VS, SC, reading and service commands.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With SAT on the eight commands are refused and logged from MQTT, REST and port 25238 on both boards, SAT itself can still send SH; red on the old code, green on the fix
- [ ] #2 With SAT off all of them are accepted
- [ ] #3 Hot water commands HW, SW, BW and MW are never blocked by this rule
- [ ] #4 ADR-380 is accepted by Robert and the register entry exists
- [ ] #5 Manual, MQTT and REST docs and the release notes name the commands
<!-- AC:END -->

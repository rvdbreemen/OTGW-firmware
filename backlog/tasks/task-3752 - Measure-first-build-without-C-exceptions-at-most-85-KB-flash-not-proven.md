---
id: TASK-3752
title: 'Measure first: build without C++ exceptions, at most 85 KB flash, not proven'
status: To Do
assignee: []
created_date: '2026-12-23T12:59:30Z'
labels:
  - flash-size
  - research
milestone: 2.1.0
dependencies: []
ordinal: 3711000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The unwind tables of our build are 93985 B. The catch in webSocketStuff.ino:540-547 was hit 502 times in one run (TASK-3122); without it each miss is a restart. So the WebSocket broadcast must first be unable to throw. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 One measurement build gives the real saving; it is not shipped
- [ ] #2 A written go or no-go with the cost of a WebSocket broadcast that cannot throw
<!-- AC:END -->

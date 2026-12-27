---
id: TASK-3904
title: >-
  OTGW32: a command from REST or MQTT that is refused later is also reported
  outside telnet
status: To Do
assignee: []
created_date: '2026-12-27T07:54:11Z'
labels:
  - firmware
  - ot-direct
milestone: 2.0.1
dependencies: []
priority: low
ordinal: 3860000
workflow_history:
  - at: '2026-12-27T07:54:16Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On an OTGW32 a command from REST or MQTT waits as text and runs later (ADR-242). When OT-Direct refuses it at that moment, for example BS= or TP= with a full queue to the boiler, only telnet shows it. REST has already answered 202, which is right: it means "in the queue" (docs/api/README.md). On a PIC board reportCommandDropped() (OTGW-Core.ino:4010) reports a dropped command; it does this for the PIC queue only.

Seen on an OTGW32 test gateway with RC3 (beta.999); the cause was read in the code of beta.1014.

Robert, interactive in the coordinator session, 2026-12-27, 08:50, asked which new tasks for 2.0.1 may be made: "Late weigering zichtbaar".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On an OTGW32 a command from REST or MQTT that OT-Direct refuses when it runs is published on otgw-firmware/command_dropped and counted in cmd_dropped of /api/v2/device/info, as on a PIC board
- [ ] #2 A command that is done publishes nothing extra, and command_retry_exceeded goes back as on a PIC board
- [ ] #3 Host test on the real code, red on the old code and green on the fix
- [ ] #4 docs/api/README.md and docs/api/MQTT.md say that this also goes for an OTGW32
- [ ] #5 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

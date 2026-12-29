---
id: TASK-3904
title: >-
  OTGW32: a command from REST or MQTT that is refused later is also reported
  outside telnet
status: Done
assignee: []
created_date: '2026-12-27T07:54:11Z'
updated_date: '2026-12-29T20:11:28Z'
field_updated_at:
  status: '2026-12-29T20:11:28.188Z'
  content: '2026-12-29T20:11:28.188Z'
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
  - at: '2026-12-29T20:11:28Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3, 4, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On an OTGW32 a command from REST or MQTT waits as text and runs later (ADR-242). When OT-Direct refuses it at that moment, for example BS= or TP= with a full queue to the boiler, only telnet shows it. REST has already answered 202, which is right: it means "in the queue" (docs/api/README.md). On a PIC board reportCommandDropped() (OTGW-Core.ino:4010) reports a dropped command; it does this for the PIC queue only.

Seen on an OTGW32 test gateway with RC3 (beta.999); the cause was read in the code of beta.1014.

Robert, interactive in the coordinator session, 2026-12-27, 08:50, asked which new tasks for 2.0.1 may be made: "Late weigering zichtbaar".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On an OTGW32 a command from REST or MQTT that OT-Direct refuses when it runs is published on otgw-firmware/command_dropped and counted in cmd_dropped of /api/v2/device/info, as on a PIC board
- [x] #2 A command that is done publishes nothing extra, and command_retry_exceeded goes back as on a PIC board
- [x] #3 Host test on the real code, red on the old code and green on the fix
- [x] #4 docs/api/README.md and docs/api/MQTT.md say that this also goes for an OTGW32
- [x] #5 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: fix merged to dev 6c69102af (beta.1048; fix(otd): report an OTGW32 command refused later on command_dropped). OTGW32 refused REST/MQTT commands are published on otgw-firmware/command_dropped and counted in cmd_dropped of /api/v2/device/info as on a PIC board; cmd_dropped counter, command_retry_exceeded latch cleared except for PR=/PM=; docs/api/README.md and docs/api/MQTT.md updated; tests/test_otd_loop_task_commands.py old 3 failures -> fixed 11/11; evaluate --quick 115 passed, 0 failed (health 99.2%). AC1-AC5 ticked.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29: fix shipped in 6c69102af (beta.1048). AC1 command_dropped topic + cmd_dropped counter on OTGW32; AC2 accepted command reports nothing extra and command_retry_exceeded returns as on PIC; AC3 host test red old (3 failures) -> green (11/11); AC4 docs/api README + MQTT updated; AC5 evaluate --quick 115/0.
<!-- SECTION:FINAL_SUMMARY:END -->

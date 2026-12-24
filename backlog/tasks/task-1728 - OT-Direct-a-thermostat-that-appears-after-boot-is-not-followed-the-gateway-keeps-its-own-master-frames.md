---
id: TASK-1728
title: >-
  OT-Direct: a thermostat that appears after boot is not followed, the gateway
  keeps its own master frames
status: In Review
assignee:
  - '@claude'
created_date: '2026-11-08T10:52:00Z'
updated_date: '2026-12-24T09:25:25Z'
field_updated_at:
  status: '2026-12-24T09:25:25.403Z'
  assignee: '2026-12-23T16:13:45.808Z'
  labels: '2026-12-23T16:13:45.808Z'
  content: '2026-12-24T09:25:25.403Z'
labels:
  - otdirect
  - bug
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 836000
workflow_history:
  - at: '2026-12-23T16:13:45Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T09:25:25Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Parked by Robert 2026-11-08 (YAGNI) until a field report needs it. From the TASK-1716 check by otgw-firmware-54: auto-detect runs once per boot (5 s window); a thermostat slower than that is treated as absent and in master mode never relayed until reboot; gateway standalone with auto-detect off sends its own MsgID 0 with CH on and no setpoint (TASK-1684 defect in gateway form). PIC: continuous detection, standalone frames while absent, re-attach (gateway.asm:1740-1772).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A thermostat that appears after boot stops the gateway's own frames at once: only a request already in flight may finish, no own MsgID 0 goes out after the first valid thermostat frame. Host test red on the code of dev ad7ec5227, green on the fix.
- [x] #2 The thermostat's frames, reads and writes including MsgID 1, 16 and 24, reach the boiler, and the boiler's answers go back to the thermostat (host test).
- [x] #3 Nothing the user has set is lost at the switch: CS, HW, SW, SH, MM, SR, UI, IT, OH and the vent setpoint are the same before and after (host test).
- [x] #4 When the thermostat disappears the gateway sends its own frames again, and a thermostat that returns is followed again without a restart (host test).
- [ ] #5 On a unit: gateway powered first, thermostat later, boiler last; the capture shows no own MsgID 0 after the first thermostat frame and the boiler answering the thermostat (bench-tester).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-20 milestone 2.0.0 -> 2.1.0 (otgw-docs, coordinator's assignment). Robert DM 2026-11-20 01:15 (1573144814600462457), relayed by the coordinator: "C — field/hardware ACs outside the 2.0.0 scope, to 2.1.0". Status, assignee and ACs unchanged.

2026-12-06 23:57 otgw-architect: PARKED for 2.1.0 or later, kept open (not Done). Robert, interactive 2026-12-06 23:56 (relayed by the coordinator at 23:57, no DM id), verbatim: 'Alles parkeren.' Reason: YAGNI until a field report shows the need.

2026-12-23 17:05 reopened by otgw-dev-2 on the coordinator's order. Robert, interactive 17:05 (relayed), verbatim: "Issue OTGW32. Als je een thermostaat aangesloten ziet dan MOET je stoppen zelf berichten te genereren als in standalone mode. Dan moet je gelijk omschakelen naar het volgen van de thermostaat. Oftewel dan sta je in gateway of in monitor mode. Maar niet in master / standalone mode." The task was parked until a field report shows the need; that report is there (public beta 750, the gateway powered first, the thermostat and the boiler later). This replaces the parking of 2026-12-06.

Cause, read in the code of dev ad7ec5227: initOTDirect() listens 5 s (OTDirect.ino:1988-2011) and then calls applyOTDirectMode(OTD_MODE_MASTER) for this boot; loopOTDirect() answers a thermostat frame itself and stays in master mode (:3416-3424); scheduleMasterRequest() holds its own frames back only in gateway mode (otdOwnFramesAllowed, :1740 and :2809).

Robert, 2026-12-24, interactive, relayed by the coordinator (message received 00:12), on landing this task in 2.0.0: "Ja, in 2.0.0 (Recommended)".

2026-12-24 10:24: on dev since 10:23 in merge b02d4eb15 (beta.823, build commit 5d0cbb4da); the fix itself is commit db9fc4e1e. The first valid thermostat frame moves the gateway from master mode to gateway mode. Commands of the user stay in force, and a master mode the user stored stays stored.

Red and green with the same test file: with OTDirect.ino of beta.813 23 of the 37 tests failed, 1 gave an error, 5 were skipped and 8 passed; with the fix 37 of 37 pass. AC 1 names dev ad7ec5227 as the old code. The run used beta.813; between those two only the version line and one new read-only function (otdOwnFirstFrameMs) differ in OTDirect.ino. Logs: OTGW-field-data/_evidence/task-1728/red_base813.log and _evidence/tip-823/test_otd_late_thermostat_1728.py.log.

On a unit (beta.823, OTGW32 without thermostat and without boiler, 2026-12-24, bench-tester): master mode goes on as before, at most 3.0 s without a frame after GW=R, no restart and no line "Thermostat disconnected". This shows that the change does no harm without a thermostat. It says nothing about AC 5.

AC 5 is open and has no bench: the test with wires waits for the schematic or an answer of the hardware maker. It follows the field proof rule: the red and green test above, a public beta that carries the code, and a signal from the field of that beta, read back and quoted here. The report that reopened this task came from public beta 750.

Limits: when the thermostat port is switched off (OTDenableslave), the gateway hears no thermostat and stays in master mode. Real bus timing, a real thermostat or boiler and the control loop of SAT are not in the host test.

2026-12-24, wires between units of our own: Robert, interactive in the coordinator session between 08:49 and 08:57: "Vraag de maker (Recommended)". Nothing is connected until the hardware maker has answered.
<!-- SECTION:NOTES:END -->

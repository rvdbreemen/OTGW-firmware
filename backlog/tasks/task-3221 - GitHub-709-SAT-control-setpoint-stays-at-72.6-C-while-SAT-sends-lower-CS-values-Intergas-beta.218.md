---
id: TASK-3221
title: >-
  GitHub #709: SAT control setpoint stays at 72.6 C while SAT sends lower CS
  values (Intergas, beta.218)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T15:35:00Z'
updated_date: '2026-12-03T17:20:00Z'
labels:
  - github
  - bug
  - waiting-reporter
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1225000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
https://github.com/rvdbreemen/OTGW-firmware/issues/709 by JacobLotz. Field data on beta.218 (before the PWM and fail-safe changes): chSet stays 72.6 from 18:05 to 21:33 while SAT final_setpoint is 10 and pid_output 22.6; CS= is acknowledged, flow 55-74 C with the room at 18.3-18.5 C. The reporter attached a recording (.bin renamed .txt) and a log excerpt. Needs: read the recording, check against beta.522 (SAT behaviour is Sergeant D's, so any change goes through the SAT rules). First ask the reporter for a capture on beta.522.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 18:2x: recording decoded (beta.218+43f24ee, boot 7, 204.3 s, 1961 records): CS= 28.6 then 10.0 every 5 s all acked, CH=0 at 41 s, flame off 5 s later; no MsgID 1 frame in any direction; no frame near 72.6; the 72.6 C episode is NOT in the recording; max flow 60.8. CS 69.2 ack vs final_setpoint 10 in the issue excerpt are 1.3 s apart (PWM OFF, entry 230), nothing stale. H1 (stale graph) not supported, H4 open (thermostat never sends MsgID 1, CS= has no bus effect). Sergeant D entries relied on, all agree: 5, 26, 230, 288, 289, 429, 334, 335, 408. Comment posted on the issue asking for a beta.522 recording, device/info, settings, models and the graph value: https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-7386339612 . Waiting for the reporter; no code, no SAT change proposal. Next: equipment matrix check (Intergas, thermostat model) before any claim.
<!-- SECTION:NOTES:END -->

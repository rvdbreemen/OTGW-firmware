---
id: TASK-3221
title: >-
  GitHub #709: SAT control setpoint stays at 72.6 C while SAT sends lower CS
  values (Intergas, beta.218)
status: To Do
assignee: []
created_date: '2026-12-03T15:35:00Z'
labels:
  - github
  - bug
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1225000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
https://github.com/rvdbreemen/OTGW-firmware/issues/709 by JacobLotz. Field data on beta.218 (before the PWM and fail-safe changes): chSet stays 72.6 from 18:05 to 21:33 while SAT final_setpoint is 10 and pid_output 22.6; CS= is acknowledged, flow 55-74 C with the room at 18.3-18.5 C. The reporter attached a recording (.bin renamed .txt) and a log excerpt. Needs: read the recording, check against beta.522 (SAT behaviour is Sergeant D's, so any change goes through the SAT rules). First ask the reporter for a capture on beta.522.
<!-- SECTION:DESCRIPTION:END -->

---
id: TASK-3915
title: >-
  Web UI: the boiler link on the connection map follows boilerconnected on
  OT-Direct
status: To Do
assignee: []
created_date: '2026-12-27T10:56:05Z'
labels:
  - webui
  - github
milestone: 2.0.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/issues/747
priority: medium
ordinal: 3871000
workflow_history:
  - at: '2026-12-27T10:56:10Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3732, from the suggestion in https://github.com/rvdbreemen/OTGW-firmware/issues/747 to use both thermostatconnected and boilerconnected on OT-Direct. The closing reply in the issue says that the boiler link is not changed yet.

Today fetchConn() in data/v2.js (line 4891 on origin/dev 441cfabca) takes otgwconnected for the boiler on OT-Direct. The firmware makes that value true when the boiler or the thermostat is heard (evaluateOTBusLiveness() in OTGW-Core.ino). So with a thermostat that talks and a boiler that is silent, the map would show the boiler as connected. This is from reading the code: reproduce it first.

Care: OT-Direct also clears otgwconnected at once when the boiler does not answer a status request, while boilerconnected stays true for 30 seconds after the last boiler frame. So the change can show a lost boiler later than today; look at that and write down what is chosen. In loopback mode the firmware counts its own answers as a boiler, on purpose.

ADR-155 (Accepted) says that the boiler link follows otgwconnected on OT-Direct, so it needs an amendment that Robert accepts.

Robert, typed in the coordinator session, 2026-12-27: "Maak er taken van." (11:53) and then "Voeg ze in RC5" (11:54, passed on by the coordinator). Milestone 2.0.0, in RC5, by otgw-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The fault is reproduced first: with thermostat frames and a silent boiler on OT-Direct in gateway mode, the map shows the boiler as connected. When that does not happen, the task stops here and the notes say why
- [ ] #2 Robert has accepted the amendment of ADR-155 before the code is on dev
- [ ] #3 A test on the real page code (data/v2.js) is red before the change and green after: on OT-Direct the boiler link is connected with boilerconnected true, and disconnected and a connection issue with false, also when otgwconnected is true
- [ ] #4 The notes say how long it takes before a lost boiler shows, before and after the change
- [ ] #5 The Original OTGW (PIC) and the thermostat link are unchanged; a test shows it
- [ ] #6 Screenshot of the connection map before and after, with synthetic data
- [ ] #7 Bench on an OTGW32: the boiler link with a boiler that answers, and after it stops, with a thermostat that keeps talking
- [ ] #8 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

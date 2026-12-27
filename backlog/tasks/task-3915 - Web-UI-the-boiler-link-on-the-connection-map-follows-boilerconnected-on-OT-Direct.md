---
id: TASK-3915
title: >-
  Web UI: the boiler link on the connection map follows boilerconnected on
  OT-Direct
status: To Do
assignee: []
created_date: '2026-12-27T10:56:05Z'
updated_date: '2026-12-27T19:05:43Z'
field_updated_at:
  content: '2026-12-27T19:05:43.074Z'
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
  - at: '2026-12-27T19:05:41Z'
    checked: {ac: [7]}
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
- [ ] #3 A test on the real page code (data/v2.js) is red before the change and green after: on OT-Direct the boiler link is connected only when boilerconnected and otgwconnected are both true, and disconnected and a connection issue when either is false
- [ ] #4 The notes say how long it takes before a lost boiler shows, before and after the change
- [ ] #5 The Original OTGW (PIC) and the thermostat link are unchanged; a test shows it
- [ ] #6 Screenshot of the connection map before and after, with synthetic data
- [x] #7 Bench on an OTGW32: the boiler link with a boiler that answers, and after it stops, with a thermostat that keeps talking
- [ ] #8 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-webui, 2026-12-27: the fault is reproduced and repaired, page only. On OT-Direct the boiler link now needs otgwconnected and boilerconnected; the PIC and the thermostat link are unchanged. The ADR-155 amendment is Proposed.

Reproduced with the real evaluateOTBusLiveness() in a host simulation (tests/test_boiler_link_silent_boiler_3915.py, 2 of 2): with a talking thermostat and a silent boiler otgwconnected stays true for the whole minute, boilerconnected is false from 30 s on.

Time before a lost boiler shows. With a talking thermostat: before the change never, after it about 30 s plus the next health poll. Without a thermostat: at the first status request without an answer, before and after. This comes from the simulation, not from a unit.

Evidence, 12:07 to 12:20: otd-thermostat-link-3732 15 of 15, on the old page the boiler case is red. connection-states-3914 (headless Chrome, fake gateway, also covers TASK-3914) 4 of 4 with the suite; on the old page the connecting case and the silent boiler case are red. connection-map-text-fits 3 of 3. Pictures before and after: OTGW-field-data/_builds/artifacts-b2b/tests-stack/shots-liveold and shots-live1037. evaluate.py --quick 114 passed, 0 failed.

Not verified: the bench test on an OTGW32 (AC 7), which needs a build first.

Text of criterion 3 changed. Robert, interactive in the coordinator session, answer read back from the session log of 2026-12-27 12:56 UTC: "Ja, aanpassen (Recommended)". The option said: the criterion then agrees with the accepted ADR and with the code. The old text: "A test on the real page code (data/v2.js) is red before the change and green after: on OT-Direct the boiler link is connected with boilerconnected true, and disconnected and a connection issue with false, also when otgwconnected is true".

Criterion 7, bench 2026-12-27 on an OTGW32 without PSRAM with 2.0.0-beta.1042+754da91, two rounds of a replay (40 s thermostat and boiler, then 80 s only the thermostat). Boiler link green while the boiler answered; boilerconnected false at second 69 to 70, 30 s after the last boiler message; the page showed the boiler as disconnected at second 80 and 82, about 41 s after that message, and it stayed so for the rest of the silence. Thermostat green all the time, otgwconnected true, and the boiler green again in the next round. The steps first said red by second 75; that limit was corrected to 87 after the run, because the page asks for the health answer only every 15 s. Firmware and page were not changed for it.

Limit of criterion 7: both sides were replayed messages, no real boiler that stops. Robert, interactive in the coordinator session, 2026-12-27T19:02:51Z: "Ja, naspelen volstaat (Recommended)". Evidence: OTGW-field-data/bench-unit2/ram/rc5/3915.json, read by otgw-docs, and the ledger of beta.1042+754da91 (19:41 and 19:44).
<!-- SECTION:NOTES:END -->

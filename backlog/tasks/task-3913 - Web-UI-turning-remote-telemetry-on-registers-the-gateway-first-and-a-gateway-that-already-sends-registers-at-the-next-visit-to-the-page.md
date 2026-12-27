---
id: TASK-3913
title: >-
  Web UI: turning remote telemetry on registers the gateway first, and a gateway
  that already sends registers at the next visit to the page
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-27T10:02:07Z'
updated_date: '2026-12-27T10:02:26Z'
field_updated_at:
  status: '2026-12-27T10:02:26.816Z'
  assignee: '2026-12-27T10:02:26.816Z'
labels:
  - webui
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3869000
workflow_history:
  - at: '2026-12-27T10:02:15Z'
    status: To Do
  - at: '2026-12-27T10:02:26Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today the registration and remote telemetry are two switches that never change each other (ADR-401, point 4), and a gateway in use registers only after the user answers the card. So a gateway can send recordings without a registration. Web files only, by otgw-webui, as beta.1031. It needs a new ADR that amends ADR-401.

Robert, interactive in the coordinator session, 2026-12-27, answer received 10:39. To the question how to get "register first, then remote telemetry" he chose none of the options and typed: "Nee, de Younes moet altijd via de browser registreren, ongeacht wat er vervolgens met Remote wordt ingesteld dus registratie gaat via de browser Remote deletie. Als dat aangezet wordt dan doet de fee nog wat registratie en uploaden van data." (dictated; "Younes" is read as "units" and "Remote deletie" as "remote telemetry"). So the gateway never registers by itself. To the question what happens when somebody turns the registration off but wants remote telemetry: "Telemetry aan = registreren (Recommended)"; that option said that turning telemetry on includes the registration, that the text says so, and that there is no telemetry without a registration.

Robert, interactive in the coordinator session, 2026-12-27, 10:54, on a gateway that had telemetry on already and is never opened in a browser after the upgrade: "Doorgaan, registratie bij bezoek (Recommended)". The upload goes on; the registration follows when somebody opens the page.

Robert, interactive in the coordinator session, 2026-12-27, 10:58, on when: "In RC5 (Recommended)".

Open, to settle in the ADR before it is built: (a) a gateway with telemetry on whose user turned the registration off on purpose; (b) what happens to telemetry when the user turns the registration off later; (c) ADR-401 says "Send nothing before the user has pressed the button of the step or the card", and a gateway that already sends would register without that.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Turning remote telemetry on in the web page, in the wizard and in Settings, also turns the registration on and sends it before telemetry is turned on; the text at the switch says so before the user chooses
- [ ] #2 A gateway that has remote telemetry on and was never asked about the registration registers by itself at the next visit to the page; until then its upload goes on
- [ ] #3 The gateway never sends the registration itself; only the browser does
- [ ] #4 A new ADR amends ADR-401 and answers the three open points of the description; Robert accepts it before the code is on dev
- [ ] #5 A gateway with remote telemetry off keeps its own choice for the registration, and off stays off
- [ ] #6 When the server does not answer, the page says what happened with both choices, and the retries of ADR-415 still work
- [ ] #7 Browser tests are red on the old page and green on the new one for the first, second and fifth criterion; python evaluate.py --quick shows no new FAIL
- [ ] #8 The texts are in all five languages, and chapter 3 of the manual (en, nl) and the remote telemetry guide say the same
<!-- AC:END -->

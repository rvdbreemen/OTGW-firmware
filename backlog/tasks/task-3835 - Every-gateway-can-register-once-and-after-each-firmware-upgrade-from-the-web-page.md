---
id: TASK-3835
title: >-
  Every gateway can register once and after each firmware upgrade, from the web
  page
status: To Do
assignee:
  - '@otgw-heap'
  - '@otgw-webui'
  - '@otgw-ux-designer'
created_date: '2026-12-24T21:49:49Z'
labels:
  - telemetry
  - registration
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3833
priority: high
ordinal: 3791000
workflow_history:
  - at: '2026-12-24T21:49:53Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 21:51 on 2026-12-24: "Bouw statistiek verzameling in 2.0.0. Conform je voorstel vanuit de browser." The additions of that evening, 21:52 to 22:35, are in OTGW-field-data/_comms/robert_dm_answers_2026-12-22.md.

22:35: "8 ja": skipping the step in the wizard switches sharing off, also for the reports after an upgrade, until the user switches it on in Settings.

The browser of the user sends eight values and the telemetry id to our server. It is on unless the user switches it off, and nothing is sent before the user presses Continue or OK.

Design: OTGW-field-data/_comms/design-registration-statistics_2026-12-24.md; its first block, by the coordinator, wins where the two differ.

Owners: otgw-heap (storage and REST, directly after TASK-3833), otgw-webui (page), otgw-ux-designer (texts), otgw-bench-tester (bench).

Open with Robert (the coordinator, 22:49 on 2026-12-24): which release candidate, how long a registration stays on the server, and how visible the card is. Do not build these three before the answer is in the design file.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The wizard shows the step after the telemetry question and before the SAT question, with the switch on.
- [ ] #2 Skipping (switch off) stores off; nothing is sent then or after an upgrade.
- [ ] #3 A gateway in use shows the card until OK is pressed once, and never after that.
- [ ] #4 No request goes to the server before Continue or OK.
- [ ] #5 The body holds the fields of part 2 and no others; place at 0.1 degree or empty.
- [ ] #6 The consent value is right in all five states and directly after an answer.
- [ ] #7 After a 2xx the gateway stores the reported release; the next page load sends nothing.
- [ ] #8 After an upgrade and after a downgrade one report follows without a question.
- [ ] #9 Off survives a restart, OTA, filesystem flash, restored `settings.ini` and a posted settings dump. That dump also cannot answer the question for the user.
- [ ] #10 A missing server path, no internet or a refusal does not delay or break the wizard.
- [ ] #11 Settings > System shows the switch, the id and the last reported release, also without PSRAM.
- [ ] #12 Telemetry opt-in, consent text and `consent_ver` are unchanged.
- [ ] #13 Every rule has a red and green test; the size gates pass.
<!-- AC:END -->

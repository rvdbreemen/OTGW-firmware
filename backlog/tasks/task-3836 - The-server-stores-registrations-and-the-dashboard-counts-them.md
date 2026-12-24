---
id: TASK-3836
title: The server stores registrations and the dashboard counts them
status: To Do
assignee:
  - '@dashboard-builder'
created_date: '2026-12-24T21:49:54Z'
updated_date: '2026-12-24T21:57:57Z'
field_updated_at:
  content: '2026-12-24T21:57:57.445Z'
labels:
  - telemetry
  - registration
  - dashboard
milestone: 2.0.0
dependencies: []
references:
  - TASK-3835
priority: high
ordinal: 3792000
workflow_history:
  - at: '2026-12-24T21:49:55Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 21:51 on 2026-12-24: "Bouw statistiek verzameling in 2.0.0. Conform je voorstel vanuit de browser." The additions of that evening, 21:52 to 22:35, are in OTGW-field-data/_comms/robert_dm_answers_2026-12-22.md.

Robert, typed, 22:26: "Rol ook een dashboard uit die laat zien hoeveel units totaal geregistreerd zijn en de statistieken die nu bij registratie verzameld worden moeten dan ook meegerekend worden op het statistieken tabblad."

Design, parts 6 and 11: OTGW-field-data/_comms/design-registration-statistics_2026-12-24.md; its first block, by the coordinator, wins where the two differ.

Criteria 1 to 6 are the server, 7 to 13 the dashboard. Local work only: every live step waits for a yes of Robert.

Decided by Robert, interactive in the coordinator session on 2026-12-24, 22:52 and 22:55:
- Release candidate: "RC3 wacht erop". RC3 comes only when the registration is built and tested and the server is ready.
- How long a registration stays on the server: "24 maanden (Recommended)", counted from the last report of that id.
- The card on gateways that are already in use: "Knopje bovenin (Recommended)", a chip in the header.
- Texts and the name "registration": "Ja, zo goed (Recommended)", file OTGW-field-data/_comms/ux/spec_task3835_registration_2026-12-24.md. They replace part 7 of the design. The sentences about the 24 months and Discord were written after that yes, from these decisions.
- Where a user asks for removal: "Privébericht Discord (Recommended)", for registration and for remote telemetry.
- Boards without PSRAM: "Overal zelfde lijst (Recommended)", the same list on every board.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A page on another origin stores a row and reads a 2xx.
- [ ] #2 Without the dashboard account nobody can read, change or delete a row; reading through the tunnel is refused.
- [ ] #3 Bad patterns, missing fields, a finer place and an old MAC id are refused; the limit gives 429.
- [ ] #4 A second row with the same id is accepted.
- [ ] #5 `delete-all` and `deregister` remove registrations; `delete-all` works without a device record.
- [ ] #6 Rules and limits of `devices` and `batches` are unchanged; the way back loses no rows.
- [ ] #7 The total of registered gateways counts ids, never rows.
- [ ] #8 The Statistics tab covers all eight values; one id counts once and the newest source wins.
- [ ] #9 One release is one bar, also when it comes from both sources.
- [ ] #10 Missing is "unknown"; every chart names its base; recording charts say they are telemetry-only.
- [ ] #11 Blocked, removed and locally excluded ids are left out; no id is in the repo.
- [ ] #12 The existing unit, storage and liveness figures do not change.
- [ ] #13 The deployment sheet has sha256, backup and way back. Nothing goes live without Robert's yes.
- [ ] #14 An id whose newest report is older than 24 months is removed from the server by a job
<!-- AC:END -->

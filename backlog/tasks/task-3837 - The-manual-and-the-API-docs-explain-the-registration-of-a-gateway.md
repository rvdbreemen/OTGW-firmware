---
id: TASK-3837
title: The manual and the API docs explain the registration of a gateway
status: To Do
assignee:
  - '@otgw-docs'
created_date: '2026-12-24T21:49:56Z'
updated_date: '2026-12-24T21:59:03Z'
field_updated_at:
  content: '2026-12-24T21:59:03.532Z'
labels:
  - docs
  - registration
milestone: 2.0.0
dependencies: []
references:
  - TASK-3835
  - TASK-3836
priority: medium
ordinal: 3793000
workflow_history:
  - at: '2026-12-24T21:49:58Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 21:51 on 2026-12-24: "Bouw statistiek verzameling in 2.0.0. Conform je voorstel vanuit de browser." The additions of that evening, 21:52 to 22:35, are in OTGW-field-data/_comms/robert_dm_answers_2026-12-22.md.

Design, part 7 ("Longer explanation" and "Existing texts to correct"): OTGW-field-data/_comms/design-registration-statistics_2026-12-24.md; its first block, by the coordinator, wins where the two differ.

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
- [ ] #1 The manual in English and Dutch holds every point of "Longer explanation".
- [ ] #2 The API docs hold the new settings keys, `source`, and the answers 400 and 409.
- [ ] #3 Every line that says that nothing is sent is corrected.
- [ ] #4 The registration has its own field list; docs/telemetry/field-list.md stays about recordings.
- [ ] #5 The changelog has a line for users.
- [ ] #6 The guide of remote telemetry says that a user asks for removal in a private message on Discord, and names no other way
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Lines that still describe the old way to ask for removal (a GitHub issue or the Discord support channel, or no way at all): docs/releases/RELEASE_NOTES_2.0.0.md line 94, docs/guides/remote-telemetry-faq.md line 19, docs/guides/remote-telemetry.md line 70. They follow the new rtel.delete_hint, part 9 of OTGW-field-data/_comms/ux/spec_task3835_registration_2026-12-24.md, and change together with the release that carries TASK-3835 (planned as beta.878), not before: the text names the registration. The text in the web page belongs to otgw-webui.

ADR-302 decision 5 still names a GitHub issue. ADR-401 changes that way (the coordinator, 22:58 on 2026-12-24). Check every place in the docs that quotes ADR-302 on this point.
<!-- SECTION:NOTES:END -->

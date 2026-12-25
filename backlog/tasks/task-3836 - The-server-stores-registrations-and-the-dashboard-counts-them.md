---
id: TASK-3836
title: The server stores registrations and the dashboard counts them
status: In Progress
assignee:
  - '@dashboard-builder'
created_date: '2026-12-24T21:49:54Z'
updated_date: '2026-12-25T16:31:31Z'
field_updated_at:
  content: '2026-12-25T16:31:31.443Z'
  status: '2026-12-25T16:31:31.443Z'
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
  - at: '2026-12-25T16:31:31Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 4, 5, 6, 14]}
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
- [x] #1 A page on another origin stores a row and reads a 2xx.
- [x] #2 Without the dashboard account nobody can read, change or delete a row; reading through the tunnel is refused.
- [x] #3 Bad patterns, missing fields, a finer place and an old MAC id are refused; the limit gives 429.
- [x] #4 A second row with the same id is accepted.
- [x] #5 `delete-all` and `deregister` remove registrations; `delete-all` works without a device record.
- [x] #6 Rules and limits of `devices` and `batches` are unchanged; the way back loses no rows.
- [ ] #7 The total of registered gateways counts ids, never rows.
- [ ] #8 The Statistics tab covers all eight values; one id counts once and the newest source wins.
- [ ] #9 One release is one bar, also when it comes from both sources.
- [ ] #10 Missing is "unknown"; every chart names its base; recording charts say they are telemetry-only.
- [ ] #11 Blocked, removed and locally excluded ids are left out; no id is in the repo.
- [ ] #12 The existing unit, storage and liveness figures do not change.
- [ ] #13 The deployment sheet has sha256, backup and way back. Nothing goes live without Robert's yes.
- [x] #14 An id whose newest report is older than 24 months is removed from the server by a job
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 otgw-docs, evidence opened and read back. Asked by dashboard-builder at 17:30. The files named here were opened; the tests were not run again. Evidence in OTGW-field-data/_evidence/task-3836_2026-12-24/. The code is on the local branch lane/registration of OTGW-dashboard, not pushed.
#1: origin_green.txt, 7 of 7 in Chromium, Firefox and WebKit; without the table the same test is red (404). Live: the first real gateway page stored its row at 17:03:56. No phone browser.
#2: local tests test_only_the_dashboard_account_reads_and_nobody_changes and test_no_reading_through_the_tunnel. Live through the public address: list and single row 404. Changing and deleting were not tried live.
#3: local tests for each missing field, bad values and 429 on the eleventh report in an hour. The 429 was not tried live, so it is not proven that the limit counts per real address.
#4: local test test_same_gateway_twice_gives_two_rows.
#5: local tests, with and without a device record. Not tried live.
#6: ac6_rules_before_after_1225.txt, everything equal and one limit rule added; way back in rehearsal_step1.txt, the reports stay. Not needed live.
#14: local test with invented old rows. According to dashboard-builder the hourly job is live since 15:42 and its run of 16:37 deleted 0; nothing on the server is old enough.
Full suite of 14:47 to 14:57: 74 modules, 654 tests, 2 modules bad; both green in the run again at 14:58, one of them after the test itself was corrected.

Open, because the live dashboard is still 0.13.7 and shows none of it: #7 to #12. #11 also needs the list of test units from Robert. #12 needs the live figures before and after. #13: the server step and the tunnel path are done, the dashboard step still needs its own yes from Robert.
Also to do: Robert removes the invented test row; a second page load must not make a second row (not checked).
<!-- SECTION:NOTES:END -->

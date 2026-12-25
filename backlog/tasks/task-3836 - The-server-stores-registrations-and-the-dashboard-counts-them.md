---
id: TASK-3836
title: The server stores registrations and the dashboard counts them
status: In Review
assignee:
  - '@dashboard-builder'
created_date: '2026-12-24T21:49:54Z'
updated_date: '2026-12-25T19:39:40Z'
field_updated_at:
  status: '2026-12-25T19:39:40.137Z'
  content: '2026-12-25T19:39:40.137Z'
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
  - at: '2026-12-25T19:39:40Z'
    from: In Progress
    status: In Review
    checked: {ac: [7, 8, 9, 10, 11, 12, 13]}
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
- [x] #7 The total of registered gateways counts ids, never rows.
- [x] #8 The Statistics tab covers all eight values; one id counts once and the newest source wins.
- [x] #9 One release is one bar, also when it comes from both sources.
- [x] #10 Missing is "unknown"; every chart names its base; recording charts say they are telemetry-only.
- [x] #11 Blocked, removed and locally excluded ids are left out; no id is in the repo.
- [x] #12 The existing unit, storage and liveness figures do not change.
- [x] #13 The deployment sheet has sha256, backup and way back. Nothing goes live without Robert's yes.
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

2026-12-25 otgw-docs, evidence opened and read back. Asked by dashboard-builder at 20:36 and 20:38. Dashboard 0.14.0 is live since 19:42. I read the files and the tests named here; I did not run the tests again and did not open the live pages. This replaces the "Open" part of the note of 17:30.
#7: Home shows the registered gateways and, next to it, how many only share remote telemetry; live 1 and 17, equal to a separate count from the tables (live_registry_1225_2034.txt). Two rows of one id counting once: local test test_ids_are_counted_never_rows.
#8: the live statistics hold all eight values, location too; each chart adds up to 18 gateways, so the one that is in both sources counts once. "The newest source wins": local tests.
#9: local test test_one_release_is_one_bar with four gateways; live, the release of the registered gateway is one bar.
#10: the browser test checks "unknown", the base of every chart and the sentence "Gateways with remote telemetry only" at the nine recording charts; screenshots with invented data in pages/. According to dashboard-builder the live pages show the same at 20:37.
#11: local tests for blocked, removed and excluded ids. None of the 14 telemetry ids known on this laptop is in the 453 files of the repository; its history was not searched. Live, no id is left out: Robert chose to go live without a list of test units ("Overslaan, uitrollen (Recommended)"), so they count for now.
#12: live_ac12_before_after_1225.txt, the last overview of 0.13.7 against the first of 0.14.0: 18 units, the same fields, states and map counts. The upload counts grew by 0.09 to 1.13 percent, which fits the uploads of the 13 minutes between them.
#13: docs/DEPLOY-0.14.0.md has the hashes (the first 16 characters of the sha256; equal to the files of commit 171ff5f), the backup and the way back per step. Robert's words for the server step, the tunnel path, the removal of the test row and the dashboard are recorded with the coordinator.
Extra for #5: delete-all without a device record also worked live at 18:22; only the invented test row went.
Not proven: a phone browser; a second page load that must not make a second row; the limit of ten an hour per real address; deregister on the live server.
Open for Robert: the list of test units, if they want one. Known older fault, not of this task: chart 8 on the Statistics tab draws no bars.
<!-- SECTION:NOTES:END -->

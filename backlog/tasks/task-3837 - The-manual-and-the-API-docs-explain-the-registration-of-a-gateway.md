---
id: TASK-3837
title: The manual and the API docs explain the registration of a gateway
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-24T21:49:56Z'
updated_date: '2026-12-25T16:28:48Z'
field_updated_at:
  content: '2026-12-25T16:28:48.522Z'
  status: '2026-12-25T16:28:48.522Z'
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
  - at: '2026-12-25T16:00:03Z'
    checked: {ac: [6]}
  - at: '2026-12-25T16:28:46Z'
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-25T16:28:48Z'
    from: To Do
    status: Done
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
- [x] #1 The manual in English and Dutch holds every point of "Longer explanation".
- [x] #2 The API docs hold the new settings keys, `source`, and the answers 400 and 409.
- [x] #3 Every line that says that nothing is sent is corrected.
- [x] #4 The registration has its own field list; docs/telemetry/field-list.md stays about recordings.
- [x] #5 The changelog has a line for users.
- [x] #6 The guide of remote telemetry says that a user asks for removal in a private message on Discord, and names no other way
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Lines that still describe the old way to ask for removal (a GitHub issue or the Discord support channel, or no way at all): docs/releases/RELEASE_NOTES_2.0.0.md line 94, docs/guides/remote-telemetry-faq.md line 19, docs/guides/remote-telemetry.md line 70. They follow the new rtel.delete_hint, part 9 of OTGW-field-data/_comms/ux/spec_task3835_registration_2026-12-24.md, and change together with the release that carries TASK-3835 (planned as beta.878), not before: the text names the registration. The text in the web page belongs to otgw-webui.

ADR-302 decision 5 still names a GitHub issue. ADR-401 changes that way (the coordinator, 22:58 on 2026-12-24). Check every place in the docs that quotes ADR-302 on this point.

Robert, interactive in the coordinator session, 22:59 on 2026-12-24. Question "Mag je Discord-naam 'number3nl' in de handleiding staan?": "Ja, in handleiding (Recommended)". So the manual names that account for removal requests. The screen keeps "the maintainer", and the release notes do not name the account.

The same moment, on the three sentences added after the approval of the texts (24 months; switch off first, then a private message; 7 days, now also for registrations): "Ja, akkoord (Recommended)".

What the manual can say about storage (the coordinator, 23:30 on 2026-12-24, from the log settings of the live server as read by dashboard-builder; source docs/PLAN-registrations.md on lane/registration in the OTGW-dashboard repo, local): "The server stores the listed values, the time and the id, for 24 months after the last report. The request log of the server keeps the time and the type of browser for 7 days. We do not store your internet address. It passes through Cloudflare."

The manual must not say that only the eight values are kept, or that nobody sees the internet address. What Cloudflare itself keeps is not known.

The order for a removal: switch the registration off first, then ask. A page that is still open can report again.

Not decided: whether the own address of the page still reaches the server. Do not write about that before the coordinator says so. Read the log settings again before the manual is published.

Correction by the coordinator, 23:49 on 2026-12-24. This replaces the sentence about the request log above: the log keeps the user agent, which names the browser, its version and the operating system. So the manual says: "The request log of the server keeps the time, the type and version of the browser and the operating system for 7 days."

The own address of the page does not reach the server any more. Reported by the coordinator as measured on the real page in three browsers with a local receiver; otgw-docs has not seen that measurement. Read its evidence before the manual says it. The text on the screen follows after an answer of Robert, expected on 2026-12-25.

2026-12-25 otgw-docs, evidence opened and read back. #6: docs/guides/remote-telemetry.md, docs/guides/remote-telemetry-faq.md and docs/releases/RELEASE_NOTES_2.0.0.md now say: turn off remote telemetry and the registration, then send the gateway ID in a private message on Discord. The old ways (a GitHub issue, the support channel) are gone from these three files, searched after the change. The account is named only in the manual.
Also done for beta.895: a section "Gateway registration" in chapter 3 of the manual, English and Dutch, with the time of each report, Cloudflare and "pseudonymous", and a line in the table of chapter 5 on where the location goes. Source: ADR-401 and the texts of the page (reg.* in v2.js and i18n/nl.json).
Not in it yet: the request log of the server. Its settings have to be read again first; dashboard-builder has the question.
#1 to #5 stay open: "Longer explanation" was not compared point by point, and the API docs, the field list and the changelog are not done.

2026-12-25, answer of dashboard-builder, read on the live server at 16:59, after the registrations went live: the request log keeps the time, the browser text as sent, the address on the server that was called, the result, how long it took and an error text, for 7 days (the oldest row was 7 days and 1 hour old). None of the newest 4000 rows holds an internet address. The manual now says so, with "about 7 days". Not known: what Cloudflare keeps.

2026-12-25 otgw-docs, evidence opened and read back. After v2.0.0-beta.895, still for the same texts.
#1: every point of "Longer explanation" compared with the section "Gateway registration" in chapter 3, English and Dutch. Added: the server at the home of the maker, that reports show when a gateway was updated, the household that place, board and ID can point to, how to register without a place, that the two switches are independent, and to write down the ID before an erase.
#2: docs/api/README.md and docs/api/openapi.yaml had the three keys, `source`, 400 and 409 since TASK-3835; now chapter 9 of the manual has them too, English and Dutch. Compared with postStatistics() in restAPI.ino.
#3: "nothing is sent" is now "no recording is sent" where it was about boards without PSRAM or a pending consent: API README, openapi.yaml, chapter 9 (English and Dutch), the guide and the FAQ. Searched after the change; what is left is about SAT, MQTT or the registration itself. The answer to remotetelemetryresetid in the docs says that a registration under the old ID stays.
#4: docs/telemetry/registration-fields.md, written from regRecord() and regSend() in v2.js; the 11 fields are the 11 columns the server filled at 17:03 today. field-list.md is not changed.
#5: CHANGELOG.md, section 2.0.0-beta.895, "Added".
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The registration of a gateway is explained in the manual (chapters 3, 5 and 9, English and Dutch), the API docs, the guide and FAQ of remote telemetry, the release notes of 2.0.0 and a field list of its own.
#1: "Gateway registration", chapter 3, compared point by point with the design.
#2: API README, openapi.yaml and chapter 9, compared with postStatistics() in restAPI.ino.
#3: the lines are changed, searched after the change.
#4: docs/telemetry/registration-fields.md; its 11 fields equal the columns of the row of the first real registration.
#5: CHANGELOG.md, 2.0.0-beta.895.
#6: commit 6b1904282.
Checks: build_manual.py --check, openapi.yaml loads as YAML, push_check.py.
Not tested: nobody outside the project has read the texts yet. What Cloudflare keeps is not known, and the field list says so. The removal within 7 days is work by hand; it has not been needed yet.
<!-- SECTION:FINAL_SUMMARY:END -->

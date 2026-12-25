---
id: TASK-3870
title: >-
  Web page: a gateway registration that fails is tried again every 5 minutes
  while the page is open
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-25T20:48:49Z'
updated_date: '2026-12-25T21:17:35Z'
field_updated_at:
  status: '2026-12-25T21:17:35.299Z'
  assignee: '2026-12-25T21:17:35.299Z'
labels:
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3835
references:
  - >-
    docs/adr/ADR-401-the-web-page-registers-a-gateway-at-the-collection-point-once-and-after-every-firmware-change-on-unless-the-user-switches-it-off-amends-adr-302-adr-318-adr-337-and-adr-362.md
priority: high
ordinal: 3826000
workflow_history:
  - at: '2026-12-25T20:48:58Z'
    status: To Do
  - at: '2026-12-25T21:17:35Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Order of Robert, 2026-12-25 21:45, typed: "Zorg dat als een registratie bij de backend niet gelijk lukt. Dat je het blijft proberen elke paar minuten in de webapplicatie".

What the page does now (read on 59a3258bc, not run): maybeRegister() in data/v2.js sends once per page load. After a failure regSent stays true, so nothing is tried until the page is loaded again or the user turns sharing on again. The 8 tries of 15 seconds (REG_TRIES, REG_AGAIN_MS) are only for the time before the first send, when the values of the gateway are not complete yet.

What changes: while the page is open and sharing is on, a failed report is followed by a new attempt every 5 minutes.

A failure is: the server does not answer, the server refuses, the time runs out, or the server accepts the report but the gateway does not store the version in statisticsreported.

For the design:
- ADR-401 says "One attempt per page load" and "There is no report on a timer". Both change, so otgw-architect writes a new ADR that amends ADR-401.
- To decide in that ADR: when only the storing failed, send the report again or only store the version again; and whether a tab in the background also tries.
- Web page only. No change in the firmware or on the server.

Milestone 2.0.0, before RC3. For otgw-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a failed report the page tries again every 5 minutes as long as it is open. Tested for each kind of failure: no answer, a refusal, a timeout, and an accepted report whose version is not stored in statisticsreported
- [ ] #2 The attempts stop after a good answer whose version is stored, and they stop when sharing is switched off, also when that is done in another browser
- [ ] #3 Nothing is sent while sharing is not on, before the first attempt and before every later one
- [ ] #4 Two attempts never run at the same time in one page, also when the user turns sharing on while an attempt runs or waits
- [ ] #5 The host or browser test for these rules is red on the code before the change and green after it; the existing registration tests stay green
- [ ] #6 A new ADR by otgw-architect that amends ADR-401 (one attempt per page load, no report on a timer) is Accepted by Robert before the code lands
<!-- AC:END -->

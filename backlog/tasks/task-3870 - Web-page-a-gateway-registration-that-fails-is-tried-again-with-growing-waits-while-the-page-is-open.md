---
id: TASK-3870
title: >-
  Web page: a gateway registration that fails is tried again with growing waits
  while the page is open
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-25T20:48:49Z'
updated_date: '2026-12-26T09:43:09Z'
field_updated_at:
  status: '2026-12-25T21:17:35.299Z'
  assignee: '2026-12-25T21:17:35.299Z'
  content: '2026-12-26T09:43:09.359Z'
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

What changes: while the page is open and sharing is on, a failed report is followed by a new attempt after 1 minute, then after 3, 5 and 10 minutes, and after that every 15 minutes. An accepted report is kept in the browser first and then written to the gateway.

This replaces "every 5 minutes" of 2026-12-25. Robert, typed in the coordinator session, 2026-12-26 10:38: "...dat hij een back-off doet, dat hij het binnen een minuut nog een keer probeert en daarna na 3 minuten en daarna na et cetera" / "pas als het backend registratie gelukt is, mag je proberen het weg te schrijven op firmware settings" / "Dat mag trouwens ook in de browser storage opgeslagen worden." The waits of 5, 10 and 15 minutes come from the coordinator.

A failure is: the server does not answer, the server refuses, or the time runs out. A report that the server accepted is not sent again when the gateway does not store the version in statisticsreported: then only the writing to the gateway is repeated.

For the design:
- ADR-407 (Accepted) amends ADR-401 and says every 5 minutes. ADR-415 by otgw-architect amends ADR-407 with the new waits and the browser storage.
- Web page only. No change in the firmware or on the server.

Milestone 2.0.0, before RC3. For otgw-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a failed report the page tries again after 1, 3, 5 and 10 minutes and then every 15 minutes, as long as it is open. Tested for each kind of failure: no answer, a refusal and a timeout, and for the whole row of waits
- [ ] #2 The attempts stop after a good answer whose version is stored, and they stop when sharing is switched off, also when that is done in another browser
- [ ] #3 Nothing is sent while sharing is not on, before the first attempt and before every later one
- [ ] #4 Two attempts never run at the same time in one page, also when the user turns sharing on while an attempt runs or waits
- [ ] #5 The host or browser test for these rules is red on the code before the change and green after it; the existing registration tests stay green
- [ ] #6 ADR-415 by otgw-architect, which amends ADR-407 (growing waits, the accepted report is kept in the browser), is Accepted by Robert before the code lands
- [ ] #7 After a 2xx answer of the server the page first keeps the accepted version in localStorage and then writes it to the gateway (statisticsreported); before a 2xx answer it writes neither. When the browser already knows that the running version of this gateway was accepted, also after a reload of the page, it does not send the report again and only writes the version to the gateway. Tested, also with a gateway that does not store the version
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: title, description, criteria 1 and 6 changed and criterion 7 added, on the order of Robert of 10:38 (text in the description), passed on by the coordinator at 10:43.

Old criterion 1: After a failed report the page tries again every 5 minutes as long as it is open. Tested for each kind of failure: no answer, a refusal, a timeout, and an accepted report whose version is not stored in statisticsreported.
Old criterion 6: A new ADR by otgw-architect that amends ADR-401 (one attempt per page load, no report on a timer) is Accepted by Robert before the code lands. That was ADR-407, Accepted on 2026-12-25.

For ADR-415 to settle: localStorage belongs to the address in the browser and not to the gateway, so the kept value needs something that tells which gateway it is; what the page does when the browser has no localStorage; and which waits hold for the writing to the gateway.
<!-- SECTION:NOTES:END -->

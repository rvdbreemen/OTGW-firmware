---
id: TASK-3838
title: >-
  On the network cable a gateway without memory that answers no web request
  restarts after 8 checks
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-24T23:15:47Z'
labels:
  - network
  - otgw32
milestone: 2.0.0
dependencies: []
references:
  - ADR-399
  - TASK-2038
priority: medium
ordinal: 3794000
workflow_history:
  - at: '2026-12-24T23:15:49Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-24 18:54, on what a gateway on the network cable must do when its memory is so full that it answers no web request: "Herstart na 8 minuten (Recommended)".

ADR-399 (Accepted, 2026-12-24), Decision: "When the cable is in use, the gateway has almost no memory and 8 checks in a row show web requests without one answer, the gateway restarts, without a chip reset and without a switch to WiFi."

TASK-2038 gives a gateway on WiFi a way out when its memory is so full that it answers no web request. On the network cable nothing happens yet: the router still answers, so the check of the cable sees no fault, and the gateway stays unreachable until somebody restarts it. ADR-399 (Accepted, Robert 2026-12-24 18:54, "Herstart na 8 minuten (Recommended)") decides what happens on the cable. Found by reading the code; no report from the field is known.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red then green: 8 stuck checks in a row on the cable give one restart with the text "Ethernet: app starved, no progress", without a reset of the network chip and without a switch to WiFi, with and without a stored WiFi network. 7 checks give nothing
- [ ] #2 An answered web request, memory that is back, or no web request in the last 120 s sets the count to 0. An answer at check 7 means that 8 new stuck checks are needed
- [ ] #3 After 7 stuck checks the requests stop and pings are not answered: nothing at the next check, and the ping rules start again from 0
- [ ] #4 Two connections that time out together do not count as an answer
- [ ] #5 An answered extra probe, or a chip reset that ends, between two checks leaves the count as it is. A change of the active network sets it to 0
- [ ] #6 At most 3 restarts. After the third, and on a board that may not restart by itself, there is one record with step 0, no chip reset and no switch to WiFi. The hour that clears the count of restarts does not run during stuck checks
- [ ] #7 The record is written before the restart, with step 4. The router address is not kept for the next start. docs/api/openapi.yaml explains step 4 and the wider meaning of step 0
- [ ] #8 Without web requests, or with enough memory, nothing changes: the tests of ADR-364, ADR-372 and TASK-2038 stay green
- [ ] #9 Bench: a unit with a network cable with its memory held, once with a client that asks for a page and once without. The first restarts, the second does not. Our bench has no unit with a cable
<!-- AC:END -->

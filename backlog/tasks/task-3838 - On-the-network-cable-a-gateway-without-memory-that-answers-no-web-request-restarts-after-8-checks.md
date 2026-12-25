---
id: TASK-3838
title: >-
  On the network cable a gateway without memory that answers no web request
  restarts after 8 checks
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-24T23:15:47Z'
updated_date: '2026-12-25T23:54:40Z'
field_updated_at:
  content: '2026-12-25T23:54:40.103Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, otgw-dev, beta.926. Built as ADR-399 says: on the cable, 8 checks in a row (one per minute) without memory, without an answered web request and with a request in the last 120 s give one restart, at most 3. One place judges a check, before every other way out of the minute check, and the rule for WiFi (TASK-2038) uses the same function.

Red on the code before it: tests/test_eth_app_starved_3838.py, classes Stuck and Quiet, 15 tests, 11 of them red, all by assertion, 0 errors; the four that only say 'nothing may happen' are green there, as they should be. Green on this code: test_eth_app_starved_3838.py 25 green, with 25 wrong variants of the rule and each of them noticed by a test. Tests of ADR-364, ADR-372 and TASK-2038 on the same tree: test_eth_dead_recovery_3628.py 44 green, test_eth_chip_reset_3740.py 104 green, test_app_starved_2038.py 32 green.

Choice for point 6 of the ADR: when a check is not stuck because a request was answered, the ping does go out. An answer of the router then proves the cable, as before; a missed ping is forgotten. Without that, the count of restarts would never go back to 0 on a gateway that is always asked for pages with little memory. A stuck check sends no ping.

Also done, not named in the ADR: a silence of the router that is forgotten by this rule starts the hour again that clears the count of restarts, and an address of the router that was still kept from an earlier dead cable is cleared before this restart.

How the count of restarts goes back to 0: only after a full hour without a stuck check and without a missed ping, counted from the start or from the last of those, and then at a ping that the router answers. When the router has not answered at all since the start, an hour with a good chip, link and address does the same. A power cut, the reset button or a crash also sets it to 0. So a gateway that gets stuck again soon after each start restarts 3 times, about 10 minutes apart, and then no more. A gateway that works for more than an hour after each restart and then gets stuck again can keep restarting; that is point 5 of ADR-399 and the same as on WiFi. Tests: test_the_third_restart_is_the_last, test_stuck_checks_start_the_hour_again, test_a_silence_that_is_forgotten_starts_the_hour_again, test_an_hour_of_answered_requests_and_pings_clears_the_count.

Changed again by beta.927 (TASK-2038, ADR-403): the check then also counts a request that was refused for lack of memory, and it asks that MQTT cannot send either. In this version a gateway that refuses every request while it reads it saw no requests, so the rule did not work under a largest free block of 2048 B.

Left as it is, for the architect to judge: (a) when the address of the router changes during stuck checks, the count goes on; the restart then still helps a gateway that answers nobody. (b) A chip reset that already began after 8 missed pings, before the first request came, is finished as before and can still end in a switch to WiFi or a restart; that window is at most about 60 s. (c) The record with step 0 after the third restart takes one of the three flash writes per boot. (d) Criterion 3 holds when the last request is more than 120 s old at the next check. When the page is closed right after check 7, check 8 still sees a request of the last 120 s and the gateway restarts, as point 1 of the decision says.

Size, from one measuring build of these seven changes together, directly on beta.895+ede7828, on 2026-12-25 (never flashed): image 2364160 B against 2361392 B (+2768 B), static RAM 224292 B against 224280 B (+12 B). This task: no static RAM, the two new fields are in a block from the heap, and about 700 B of the image. The figure per task is an estimate from function sizes and texts, not a measurement.

Not proven: the behaviour of a real W5500. No unit on the bench has a cable (criterion 9). No tick in this note.
<!-- SECTION:NOTES:END -->

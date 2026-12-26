---
id: TASK-3838
title: >-
  On the network cable a gateway without memory that answers no web request
  restarts after 8 checks
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-24T23:15:47Z'
updated_date: '2026-12-26T02:08:10Z'
field_updated_at:
  content: '2026-12-26T02:08:10.628Z'
  status: '2026-12-26T02:08:10.628Z'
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
  - at: '2026-12-26T02:08:10Z'
    from: To Do
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 8]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-24 18:54, on what a gateway on the network cable must do when its memory is so full that it answers no web request: "Herstart na 8 minuten (Recommended)".

ADR-399 (Accepted, 2026-12-24), Decision: "When the cable is in use, the gateway has almost no memory and 8 checks in a row show web requests without one answer, the gateway restarts, without a chip reset and without a switch to WiFi."

TASK-2038 gives a gateway on WiFi a way out when its memory is so full that it answers no web request. On the network cable nothing happens yet: the router still answers, so the check of the cable sees no fault, and the gateway stays unreachable until somebody restarts it. ADR-399 (Accepted, Robert 2026-12-24 18:54, "Herstart na 8 minuten (Recommended)") decides what happens on the cable. Found by reading the code; no report from the field is known.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red then green: 8 stuck checks in a row on the cable give one restart with the text "Ethernet: app starved, no progress", without a reset of the network chip and without a switch to WiFi, with and without a stored WiFi network. 7 checks give nothing
- [x] #2 An answered web request, memory that is back, or no web request in the last 120 s sets the count to 0. An answer at check 7 means that 8 new stuck checks are needed
- [x] #3 After 7 stuck checks the requests stop and pings are not answered: at the first check without a request in the last 120 s nothing happens, and the ping rules start again from 0
- [x] #4 Two connections that time out together do not count as an answer
- [x] #5 An answered extra probe, or a chip reset that ends, between two checks leaves the count as it is. A change of the active network sets it to 0
- [x] #6 At most 3 restarts. After the third, and on a board that may not restart by itself, there is one record with step 0, no chip reset and no switch to WiFi. The hour that clears the count of restarts does not run during stuck checks
- [x] #7 The record is written before the restart, with step 4. The router address is not kept for the next start. docs/api/openapi.yaml explains step 4 and the wider meaning of step 0
- [x] #8 Without web requests, or with enough memory, nothing changes: the tests of ADR-364, ADR-372 and TASK-2038 stay green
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

#3 has a new text. Robert, 2026-12-25, interactive in the coordinator session: "Tekst aanpassen (Recommended)". Old text: "After 7 stuck checks the requests stop and pings are not answered: nothing at the next check, and the ping rules start again from 0". Reason: the decision (ADR-399, point 1) looks back 120 s, so a check right after the last request still counts that request.

2026-12-26 otgw-docs, evidence opened and read. On dev in 7220bf00a (beta.926), changed by 21446d7c6 (beta.927, TASK-2038): the check now also asks that MQTT cannot send. tests/test_eth_app_starved_3838.py has 25 tests, green on the code with beta.927 too (OTGW-field-data/_comms/rc3-net-20261225/results/r1/). Red on the code of beta.883: OTGW-field-data/_comms/adr399-20261225/result-old-code-2026-12-25.txt.

#1: test_eight_checks_and_one_restart (4 cases: with and without room for a ping, with and without a stored WiFi network; old code red in all 4) and test_seven_checks_do_nothing. #2: test_an_answer_starts_the_count_again, test_memory_that_is_back_starts_the_count_again and test_no_request_starts_the_count_again, old code red. #3: test_the_page_is_closed_and_the_router_is_silent, old code red. #4: part 2 of tests/test_app_starved_2038.py, on the real web code, 32 green; the cable and WiFi use the same function. #5: test_extra_probes_that_are_answered, test_a_chip_reset_that_ends and test_another_network_in_between. #6: test_the_third_restart_is_the_last, test_one_record_and_nothing_else, test_the_record_is_written_once and test_stuck_checks_start_the_hour_again. #7: test_eight_checks_and_one_restart, test_the_router_of_an_earlier_dead_wire_is_not_kept and test_the_api_document_names_the_step. #8: test_no_request_or_enough_memory, and test_eth_dead_recovery_3628.py 44, test_link_dead_rule_3628.py 18, test_eth_chip_reset_3740.py 104 and test_app_starved_2038.py 32, all green.

Correction of the second note of beta.926: the red run on the code of beta.883 in full is 15 tests, 11 of them red with 14 failures by assertion (one test has 4 cases), 4 green, 0 errors.

#9 stays open: no unit on the test bench has a network cable.
<!-- SECTION:NOTES:END -->

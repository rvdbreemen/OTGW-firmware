---
id: TASK-3790
title: >-
  Cable: show when the last real traffic was while ping still works, count only,
  no automatic restart
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-23T23:50:43Z'
updated_date: '2026-12-26T02:28:59Z'
field_updated_at:
  status: '2026-12-26T02:28:59.829Z'
  content: '2026-12-26T02:28:59.829Z'
labels:
  - network
  - diagnostics
milestone: 2.0.0
dependencies:
  - TASK-3740
references:
  - TASK-3628
priority: low
ordinal: 3746000
workflow_history:
  - at: '2026-12-23T23:50:46Z'
    status: To Do
  - at: '2026-12-26T02:08:14Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T02:28:59Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 8]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a cable the web page, MQTT and telnet can be silent while the router still gets its ping answered. The cable check then says that all is well, because one answered ping sets its count back to 0. TASK-3740 and ADR-382 do not cover this. No field report of it is known to us; otgw-dev estimates that it is rare.

Robert, interactive 2026-12-23, answered 23:37 (coordinator session): "Eerst tellen (Recommended)". So device info shows when the last real traffic was, and nothing acts on it. A gateway in this state stays unreachable until somebody acts. Restarting was not chosen: a gateway cannot tell this state from an MQTT broker that is switched off for half an hour.

Source: OTGW-field-data/_comms/task-3740-wip-20261223/question-ping-works-rest-dead.md (local), option A. Not in the TASK-3740 lane. The figures can also help TASK-3628 criterion 2, which asks at which layer the network stops.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Device info shows, on a cable, how long ago MQTT was last connected, how long ago the last request to /api and the last byte from a client on port 25238 came in, and how long ago the gateway check last got an answer. A kind of traffic that was never seen since boot is shown as such, not as 0 seconds.
- [x] #2 After a silence the unit can still be read later: the longest stretch since boot in which the check was answered while none of the three had traffic is kept and shown. The plan says how a unit that nobody uses is told apart from a unit in trouble, or that it cannot be.
- [x] #3 Host test on the real code: ping answered and no traffic lets the times grow; each kind of traffic resets only its own time; correct across the wrap of millis().
- [x] #4 The new fields cause no restart, chip reset, switch to WiFi or other action. A test shows that the decisions of the cable check are the same with and without them.
- [x] #5 No address, network name or MAC address is in the new fields.
- [x] #6 scripts/check_static_ram.py passes: static internal RAM is at most 241843 B and not above the baseline in force at that moment.
- [x] #7 python evaluate.py --quick shows no new FAIL and the affected host tests pass.
- [x] #8 device/info shows at how many checks a reset of the network chip was due and waited only for memory, and when that was last so; a test is red on the old code.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, otgw-dev, beta.928. Device info has the text field eth_traffic_log on a cable: how long ago the last MQTT connection, web request and byte on port 25238 were, how long the check of the router was answered, and the longest silence since the start. eth_link_log also shows at how many checks a reset of the network chip was due and waited only for memory. Counting only, no action. Host test: test_eth_traffic_log_3790.py 27 green; on the code before it all 27 are red, by assertion. The decisions of the cable check with and without the field are compared in that test. Size, from one measuring build of these seven changes together, directly on beta.895+ede7828, on 2026-12-25 (never flashed): image 2364160 B against 2361392 B (+2768 B), static RAM 224292 B against 224280 B (+12 B). This task: no static RAM (48 B more in a block from the heap) and about 500 B of the image. The figure per task is an estimate from function sizes and texts, not a measurement. No tick in this note.

#1 has a new text. Robert, 2026-12-25, interactive in the coordinator session: "Tekst aanpassen (Recommended)", for the words "how long ago MQTT was last connected, how long ago the last request to /api and the last byte from a client on port 25238 came in". Old text: "Device info shows, on a cable, how long ago the last MQTT, web and port 25238 traffic was, and how long ago the gateway check last got an answer. A kind of traffic that was never seen since boot is shown as such, not as 0 seconds.".

#8 is added. Robert, 2026-12-25, for showing this in 2.0.0: "In 2.0.0". The wording is from otgw-dev and approved by the coordinator (2026-12-25 08:16): the field counts only the checks at which low memory was the one thing that held the reset back.

2026-12-26 otgw-docs: on dev in 4d30e52b4 (beta.928). No ticks yet.

How a unit that nobody uses is told apart from a unit in trouble (criterion 2, by otgw-dev): with MQTT on in part, because a unit that works has MQTT all day and the quiet time stays short. A long quiet time then means that MQTT was away while the router answered; the gateway cannot see whether the broker or the gateway was the cause. With MQTT off they cannot be told apart. The field then shows mqtt=off, and the API document says that a long quiet time can then also mean that nobody used the gateway.

2026-12-26 otgw-docs, evidence opened and read. On dev in 4d30e52b4 (beta.928). tests/test_eth_traffic_log_3790.py: 27 green; on the code before it all 27 red (OTGW-field-data/_comms/rc3-net-20261225/results/r1). #1: test_a_unit_that_works, test_never_is_not_zero, test_mqtt_that_is_switched_off. #2: test_it_is_still_there_after_the_trouble, test_a_shorter_one_does_not_replace_it, and the note above. #3: test_the_times_grow_while_the_router_answers, test_each_kind_sets_only_its_own_time, test_the_wrap_of_millis_and_the_longest_text. #4: test_the_same_with_and_without_the_counting, test_nothing_else_reads_the_new_values. #8: test_every_check_counts_while_it_waits, test_it_is_still_there_after_the_reset, test_never_when_memory_is_not_the_reason.

#5, by reading the code: eth_traffic_log has only seconds, "never" and "off"; reset_low_heap in eth_link_log is a count and a time; eth_chip_bad is one number that says which registers were wrong, not what is in them.

#6 and #7: evaluate.py --quick on dev: 0 failed. Sizes of 2.0.0-beta.934+888ed60 against 2.0.0-beta.923+6454054, for TASK-2038, TASK-3790, TASK-3791, TASK-3838, TASK-3846, TASK-3851, TASK-3858, TASK-3860 and TASK-3862 together: image 2365728 B against 2362960 B, limit 2376335 B; static RAM 221788 B against 221768 B, baseline 224248 B. scripts/check_static_ram.py passes. Evidence: OTGW-field-data/_builds/2.0.0-beta.934+888ed60.md, lines of 01:46.

Not seen on a unit: these fields need a network cable and no bench unit has one. So In Review.
<!-- SECTION:NOTES:END -->

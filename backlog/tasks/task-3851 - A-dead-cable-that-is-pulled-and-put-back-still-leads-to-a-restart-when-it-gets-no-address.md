---
id: TASK-3851
title: >-
  A dead cable that is pulled and put back still leads to a restart when it gets
  no address
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-25T07:23:24Z'
updated_date: '2026-12-27T05:41:50Z'
field_updated_at:
  status: '2026-12-27T05:41:50.112Z'
  content: '2026-12-27T05:41:50.112Z'
labels:
  - network
  - otgw32
milestone: 2.0.0
dependencies: []
references:
  - ADR-404
  - ADR-400
  - ADR-364
priority: medium
ordinal: 3807000
workflow_history:
  - at: '2026-12-25T07:23:26Z'
    status: To Do
  - at: '2026-12-26T02:29:04Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 4, 5, 6]}
  - at: '2026-12-27T05:40:22Z'
    checked: {ac: [7]}
  - at: '2026-12-27T05:41:50Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The gateway judges the network cable dead and tries the stored WiFi, which cannot be reached. Somebody pulls the cable and puts it back within about a minute, and the cable gets no address. Then no restart follows any more:

- putting it back ends the steps of ADR-364, with their restart after two failed WiFi attempts (`ethHeldAttemptGivesUp()`);
- ADR-400 leaves this cable out, because it was judged dead (`away.left` is false).

The emergency network opens and heating goes on, but the cable stays unused until somebody restarts the gateway or WiFi comes back. Found by otgw-dev by reading the code; not reported by a user.

Repair (ADR-404): when the cable is put back and the hold ends (`ethHoldUpdate()`), the exception ends too and the clock of ADR-400 starts at that moment. The rest of ADR-400 stays.

Robert, interactive, 2026-12-25, about 08:20: "Taak voor 2.0.0".

The test bench has no cable, so what a real gateway does in this case stays unproven.

Built after TASK-3846, TASK-3838, TASK-2038 and TASK-3790.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red then green, with the functions of the firmware itself: judged dead, cable out and in within a minute, WiFi out of reach, no address. Old code: no restart. New code: exactly one restart, before the emergency network opens
- [x] #2 The same when the cable was out so shortly that no 5 s check saw it: one restart, and not earlier than the times of ADR-400 counted from the moment the cable was put back
- [x] #3 A dead cable that nobody touches still gets the restart of ADR-364 after two failed WiFi attempts, and only that one
- [x] #4 No restart when WiFi is connected, when the cable gets an address, when the limit of 3 is reached, or a second time after a restart without a cable that worked
- [x] #5 The existing tests for the cable are green
- [x] #6 Image size and static RAM are measured against the build before it, and both stay under their limits
- [x] #7 Release notes and manual do not say that this repairs a hang that users reported
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, otgw-dev, beta.930. ADR-404: a cable that was judged dead and is put back counts from that moment as any other cable that was out, so a restart follows when it gets no address. Host test: the class PutBack in tests/test_restart_before_emergency_3832.py (test_restart_before_emergency_3832.py 43 green); on the code before it 6 of its 10 tests are red, by assertion and without an error. Cable tests on the same tree: test_eth_dead_recovery_3628.py 44 green, test_eth_chip_reset_3740.py 104 green. Size, from one measuring build of these seven changes together, directly on beta.895+ede7828, on 2026-12-25 (never flashed): image 2364160 B against 2361392 B (+2768 B), static RAM 224292 B against 224280 B (+12 B). This task: no static RAM and under 50 B of the image. The figure per task is an estimate from function sizes and texts, not a measurement. Not shown on a real gateway with a cable. No tick in this note.

2026-12-26 otgw-docs, evidence opened and read. On dev in e5f1d2f34 (beta.930). Class PutBack in tests/test_restart_before_emergency_3832.py; the whole file is 43 green (OTGW-field-data/_comms/rc3-net-20261225/results/r1). On the code before it 6 of the 10 tests of the class are red (OTGW-field-data/_comms/rc3-net-20261225/x3, old3851). #1: test_ac1_out_and_in_within_a_minute. #2: test_ac2_so_short_that_no_check_saw_it, test_ac2_with_a_chip_reset_first. #3: test_ac3_a_cable_that_nobody_touches. #4: test_ac4_wifi_is_connected, test_ac4_the_cable_gets_an_address, test_ac4_the_limit, test_ac4_not_a_second_time and test_ac4_the_cable_stays_out.

#5: test_eth_dead_recovery_3628.py 44, test_eth_chip_reset_3740.py 104 and test_wifi_deadlink.py 63, all green (OTGW-field-data/_comms/rc3-net-20261225/results/r1 and r4).

#6: Sizes of 2.0.0-beta.934+888ed60 against 2.0.0-beta.923+6454054, for TASK-2038, TASK-3790, TASK-3791, TASK-3838, TASK-3846, TASK-3851, TASK-3858, TASK-3860 and TASK-3862 together: image 2365728 B against 2362960 B, limit 2376335 B; static RAM 221788 B against 221768 B, baseline 224248 B. scripts/check_static_ram.py passes. Evidence: OTGW-field-data/_builds/2.0.0-beta.934+888ed60.md, lines of 01:46. This change adds no static RAM.

#7 stays open: the release notes of RC3 do not exist yet. Not shown on a real gateway with a cable.

Evidence per criterion, 2026-12-27, collected by otgw-dev-2 and checked in the files by otgw-docs. #7: the release notes of beta.934, 999 and 1017 say that the restart may help with a gateway that dropped off the network, "but we do not know that"; 999 and 1017 say that the cause of the reports is not known. The manual (docs/manuals/en/ch06-network.md and nl/h06-netwerk.md) says what the gateway does and names no report. The other chapters were searched by word, not read in full.

In Review, 2026-12-27, on the decision of the coordinator (06:44). Not proven: the restart on a real gateway with a cable; there is no such bench unit, so there are only host tests. No signal from the field was read back. That this repairs a hang that testers reported is not known, and the texts say so.
<!-- SECTION:NOTES:END -->

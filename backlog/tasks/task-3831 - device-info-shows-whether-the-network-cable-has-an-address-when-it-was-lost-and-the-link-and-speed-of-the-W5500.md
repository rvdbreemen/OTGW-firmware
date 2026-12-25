---
id: TASK-3831
title: >-
  device/info shows whether the network cable has an address, when it was lost,
  and the link and speed of the W5500
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-24T18:36:39Z'
updated_date: '2026-12-25T10:28:48Z'
field_updated_at:
  status: '2026-12-25T08:53:05.798Z'
  content: '2026-12-25T10:28:48.754Z'
labels:
  - network
  - otgw32
milestone: 2.0.0
dependencies:
  - TASK-2038
references:
  - TASK-3740
priority: medium
ordinal: 3787000
workflow_history:
  - at: '2026-12-24T18:36:42Z'
    status: To Do
  - at: '2026-12-24T23:09:17Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T08:53:05Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 19:27 on 2026-12-24: "Ja dat mag.", on the question of 19:23 for this task in 2.0.0. It belongs to TASK-3740. No change of behaviour.

A gateway on a network cable went silent on 2.0.0-beta.767. The check on the cable gave no verdict and left no record. The explanation that fits best is that the cable lost its address, but that is not proven: device/info does not show whether the cable has an address. It shows the time of the last change of some chip values (eth_chip_log) and of the last answer of the router (eth_link_log).

Two items are missing: the address on the cable now (yes or no) with the uptime of the last loss, and the link and speed as the W5500 itself reports them.

Order: after TASK-2038 and before the cable part of ADR-399. Owner: otgw-dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 GET /api/v2/device/info shows on an OTGW32 with a network chip whether the cable has an address now, and the uptime at which it was last lost, or that this never happened
- [x] #2 It shows the link and the speed as read from the W5500 itself, not from the network software of the ESP32
- [x] #3 The values are also right when the gateway is on WiFi or on its own setup network, and after a loss of the address without a loss of the link; a host test on the real source is red on the old code and green on the new
- [x] #4 Nothing else changes: no other step of the cable check, no address or other network detail in the new fields, and a board without a network chip shows no wrong values
- [x] #5 The REST documentation and the CHANGELOG name the new fields
- [ ] #6 Bench on an OTGW32 with a network cable: the fields are read with the cable in, out and in again
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
beta.869 (otgw-dev, 2026-12-25). New field eth_cable_log in GET /api/v2/device/info, only on an OTGW32 whose network chip was started: address=yes|no, lost=<uptime in s, or never>, and link, speed, duplex and the raw register as read from the W5500. Sampled every 5 s in the loop; the web request only reads the last sample. The address question uses the interface itself (localIP()) next to the flag, because the flag Ethernet.hasIP() stays up for as long as 120 s after a lease is gone while the link is up.

Tests: on the code without this change the new tests are red by assertion (11 tests, 13 failures, 0 errors). On the row 868+869+870 all network test files are green; the files and counts are in the notes of TASK-3832. The test files were not run on this commit alone. test_wifi_clear_3759.py was broken by beta.868 (it looks up two texts in the shared test model that 868 changed) and is repaired in this commit: 9 of 9 green.

Open: criterion 6 needs an OTGW32 with a network cable; our bench has none. Static RAM is not measured, there is no build yet.

Correction of the first note of beta.869: lost is 0 when the address was never lost, not the word never. The field does not show a raw register; its last value, read, is the uptime of the last valid answer of the W5500. The code, the API document and the changelog are right.

All tests are in class CableLog of tests/test_eth_chip_reset_3740.py; the whole file ran 104 of 104 green on the code of beta.870, 2026-12-24 23:54 to 2026-12-25 00:03, nothing skipped.
- #1 "GET /api/v2/device/info shows on an OTGW32 with a network chip ...": test_a_cable_that_works, test_the_address_is_lost_and_the_link_stays, test_the_address_comes_back, test_never_an_address.
- #2 "It shows the link and the speed as read from the W5500 itself ...": test_the_speed_of_the_chip. The value comes from register PHYCFGR.
- #3 "The values are also right when the gateway is on WiFi ...": test_on_wifi, test_on_the_own_network_with_a_cable_without_an_address, test_the_address_is_lost_and_the_link_stays. Red on the code without this change: 11 tests, 13 failures by assertion, 0 errors.
- #5 "The REST documentation and the CHANGELOG name the new fields": docs/api/openapi.yaml and CHANGELOG.md in ee4ba4f7c.
- #4: test_no_guess_when_the_chip_does_not_answer, test_no_guess_when_the_chip_may_not_be_read; the address itself is not in the field; the field is only written when the log of the network chip exists (read in restAPI.ino, no test of its own).

The full test run of the candidate (beta.883, 240132f1c, 2026-12-25 00:48 to 04:17, by otgw-dev-2, ledger of beta.883): 927 of 927 files have a result. 922 were green in the first run. Four red ones were tests or test tools that were behind the code; they were repaired and are green, with the firmware source unchanged. One is red on purpose (test_update_manual_guard.py, TASK-3771), accepted by the coordinator. No firmware fault was found. 8 files were not run, the ledger names them.

#6 stays open: no unit on the bench has a cable.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: ee4ba4f7c, made as 2.0.0-beta.869.
<!-- SECTION:NOTES:END -->

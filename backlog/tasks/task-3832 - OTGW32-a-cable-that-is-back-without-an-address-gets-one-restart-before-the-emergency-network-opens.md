---
id: TASK-3832
title: >-
  OTGW32: a cable that is back without an address gets one restart before the
  emergency network opens
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-24T18:45:36Z'
updated_date: '2026-12-25T10:28:50Z'
field_updated_at:
  status: '2026-12-25T08:53:08.585Z'
  content: '2026-12-25T10:28:50.695Z'
labels:
  - network
  - otgw32
milestone: 2.0.0
dependencies:
  - TASK-3831
references:
  - TASK-3740
priority: high
ordinal: 3788000
workflow_history:
  - at: '2026-12-24T18:45:40Z'
    status: To Do
  - at: '2026-12-25T08:53:08Z'
    from: To Do
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session on 2026-12-24. 19:27: "Als het netwerk stil valt, is een reboot niet een optie die we moeten proberen?" 19:28: "Ipv het noodnetwerk gelijk te starten." 19:31: "Ik wil dat je reboot voordat je het nood netwerk aanzet."

The rule is ADR-400, Accepted on 2026-12-24 (3179e9367). When the cable has worked since the last start, is back in and gets no address, the gateway first resets the network chip after 60 s, then restarts once, and only after that restart opens the emergency network (the setup portal, or the access point when a WiFi network is stored). A cable that is really out: no link means no restart, and the emergency network opens as today.

Order: after beta.862 and TASK-3831. Owner: otgw-dev. It belongs to TASK-3740.

The host tests use the real code. AC1 to AC4 must be red on the code of beta.855 (3ede088df).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red then green: cable out 40 s and back, no address, stored WiFi out of reach: no access point, a chip reset after 60 s, one restart, and the access point after that restart
- [x] #2 Red then green: cable out 20 s and back, no WiFi stored: the portal opens while the cable is out, and the restart comes about 2 minutes after its return
- [x] #3 Red then green: the cable is judged unstable (three losses in 30 s) with the link up and no address: no portal before the restart
- [x] #4 Red then green: low memory, so no chip reset: the restart comes at 3 minutes. Memory back at 2.5 minutes: no late reset, the same restart
- [x] #5 After the restart no address for 24 simulated hours: no further restart
- [x] #6 WiFi attempts run out while the chip reset runs, and after a reset that left the driver stopped: no access point before the restart; the test is red on a version that takes the link as it reads
- [x] #7 The address comes back while the emergency network waits: it does not open, and the gateway is back on the cable. With a link that keeps dropping it opens after 3 minutes
- [x] #8 Cable stays out: the emergency network opens at the times of today, no restart
- [x] #9 Address or WiFi comes back during the wait, also just before the restart: no restart
- [x] #10 Count at 3, or a board that may not restart: the emergency network opens at once
- [x] #11 A device on the portal: the restart waits until 60 s after it has left
- [ ] #12 Field: a tester on a public beta with this change pulls the cable for 10 s and for 1 minute, and the counters are read back and quoted in the notes. The test bench has no gateway with a cable
- [x] #13 A DHCP address that is lost while the link stays up counts as "no address" at the next check, also on the cable; a fixed address works as before; an address that is gone for one check only causes no chip reset and no restart. The first is red on the code of beta.855
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Repair the check "has an address" first. After a lost DHCP address with the link still up, the firmware can say "has an address" for up to 2 minutes (read in ESP-IDF 5.5 and Arduino by otgw-dev, not measured). TASK-3832 repairs this check for ADR-400 and for the 8-minute check of ADR-364. Effect: a lost address on a cable in use is seen up to 2 minutes earlier. A host test shows it red on the old check and green on the new one.
2. Build the rule of ADR-400 on the repaired check, with the host tests of AC1 to AC11.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 20:06 on 2026-12-24, on ADR-400: "Ja, zo bouwen (Recommended)". Both consequences were in the question: a cable that is really out gets no restart, and a router that takes longer than about 2 minutes to hand out addresses causes one restart of the gateway that is not needed; the heating control then stops for about half a minute.

From the coordinator, 2026-12-24 20:17: After a lost DHCP address with the link still up, the firmware can say "has an address" for up to 2 minutes (read in ESP-IDF 5.5 and Arduino by otgw-dev, not measured). TASK-3832 repairs this check for ADR-400 and for the 8-minute check of ADR-364. Effect: a lost address on a cable in use is seen up to 2 minutes earlier. A host test shows it red on the old check and green on the new one. The criteria did not change.

Test requirement of otgw-dev and otgw-architect, passed on by the coordinator on 2026-12-24, 20:18; not a criterion yet, Robert is asked about that: "A DHCP address that is lost while the link stays up counts as no address at the next check, also on the cable; a fixed address works as before; an address that is gone for one check only causes no chip reset and no restart. The first is red on the code of beta.855."

AC13 is new; it replaces the test requirement in the note above. Robert, Discord DM 1585744993467760731, 2026-12-24 20:44: "Ja op alle drie". The same answer approves both additions to ADR-400. The proof on a real cable needs a field signal, because no bench unit has a cable.

Compared with the text of ADR-400 in 365174e7c (the two additions of 20:44): the 13 criteria still fit. The section Verification of the ADR has three new host tests that no criterion names yet: (1) WiFi drops for 5 s, hours after the cable came back without an address: no restart, also when a chip reset ends during that drop; (2) WiFi that connects for 10 s every 2 minutes: the clocks go on, and the restart comes at the first check after 3 minutes at which WiFi is not connected; (3) a link that keeps dropping, with an address in between, for some simulated hours: never more restarts than the count of ADR-364 allows, and the emergency network is open after that. The ADR also asks that this restart has a reason of its own and does not write the mark of ADR-211.

From the coordinator, 2026-12-24 21:15: "The three host tests of ADR-400 (WiFi drop of 5 s hours later, WiFi for 10 s every 2 minutes, a link that keeps dropping for hours) must be green before this task goes to In Review."

beta.870 (otgw-dev, 2026-12-25). Built as ADR-400 says. Robert approved both additions to the ADR and the extra criterion about an address that is lost while the link is up: "Ja op alle drie" (Discord DM 1585744993467760731, 2026-12-24 20:44, relayed by the coordinator). otgw-architect approved the source by reading, 2026-12-24 21:46; the source has not changed since.

Red on the code of beta.855: 8 tests, 10 failures by assertion, 0 errors (classes Order and AddressFlag: criteria 1 to 4 and the lost address). Green on this code: tests/test_restart_before_emergency_3832.py, 33 of 33, nothing skipped.

The tests ADR-400 names, all green: a WiFi drop of 5 s hours later = test_a_short_drop_of_wifi_gives_no_restart and test_a_chip_reset_that_ends_during_a_short_drop_gives_no_restart; WiFi that connects for 10 s every 2 minutes = test_a_wifi_that_comes_for_10_s_changes_nothing; a link that keeps dropping for hours = test_a_cable_that_keeps_dropping_for_two_simulated_hours; an address lost with the link up = class AddressFlag (red on beta.855).

20 deliberately wrong versions of the code are each noticed by a test, and each on the right reason of the restart. Found on the way: a cable pulled 1 to 12 s before the restart gives no restart for the cable. With almost no memory WiFi then has a restart of its own, after ten failed attempts; that is an older rule.

Found while stacking on beta.868, before any commit: after a start on the cable the order to start WiFi was thrown away as soon as the cable was in use. Repaired, with the tests of class StartOnTheCable, also for a cable that goes, comes back during the wait and goes again.

Tests on the row 868+869+870: see OTGW-field-data/_comms/task-3832-20261224/ for the probes. test_eth_chip_reset_3740 104 of 104, test_eth_dead_recovery_3628 44, test_wifi_deadlink 63, test_wire_return_30s_3485 53, test_app_starved_2038 32, test_wifi_clear_3759 9, and all other test files that use the shared network model or read the network sources. Not run: the full test set; the candidate gets that.

Not provable on our bench: no unit has a network cable. Host tests only. It needs a signal from a unit on a cable, so this task ends In Review.

All tests are in tests/test_restart_before_emergency_3832.py: 33 of 33 green, nothing skipped, 2026-12-25 00:06. "Red" is the code of beta.855 (3ede088df): 10 failures by assertion, 0 errors.
- #1 "Red then green: cable out 40 s and back ...": test_ac1_stored_wifi_out_of_reach, red then green.
- #2 "Red then green: cable out 20 s and back, no WiFi stored ...": test_ac2_nothing_stored, red then green.
- #3 "Red then green: the cable is judged unstable ...": test_ac3_an_unstable_cable, red then green, with and without a stored network.
- #4 "Red then green: low memory, so no chip reset ...": test_ac4_low_memory, red then green, also with the memory back at 2.5 minutes.
- #5 "After the restart no address for 24 simulated hours ...": test_ac5_no_second_restart.
- #6 "WiFi attempts run out while the chip reset runs ...": test_ac6_the_attempts_run_out_during_the_reset_or_with_a_stopped_driver, test_ac6_a_stopped_driver_and_a_device. The wrong variant "the link is taken as it reads" is red.
- #7 "The address comes back while the emergency network waits ...": test_ac7_the_address_comes_back_while_the_network_waits, test_ac7_a_link_that_keeps_dropping.
- #8 "Cable stays out ...": test_ac8_the_cable_stays_out.
- #9 "Address or WiFi comes back during the wait ...": test_ac9_address_or_wifi_back_just_before_the_restart.
- #10 "Count at 3, or a board that may not restart ...": test_ac10_no_restart_possible.
- #11 "A device on the portal ...": test_ac11_a_device_on_the_portal.
- #13 "A DHCP address that is lost while the link stays up ...": test_an_address_that_comes_and_goes_with_the_link_up and test_the_minute_check_counts_from_the_first_minute (both red on beta.855), test_a_fixed_address_works_as_before, test_an_address_that_is_away_at_one_check.

The full test run of the candidate (beta.883, 240132f1c, 2026-12-25 00:48 to 04:17, by otgw-dev-2, ledger of beta.883): 927 of 927 files have a result. 922 were green in the first run. Four red ones were tests or test tools that were behind the code; they were repaired and are green, with the firmware source unchanged. One is red on purpose (test_update_manual_guard.py, TASK-3771), accepted by the coordinator. No firmware fault was found. 8 files were not run, the ledger names them.

Evidence folder: OTGW-field-data/_comms/task-3832-20261224/ (old3832-row.txt = the red run, test_restart_before_emergency_3832-run.txt = the green run).

#12 stays open: it needs a signal from the field.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: 603dcc486, made as 2.0.0-beta.870.
<!-- SECTION:NOTES:END -->

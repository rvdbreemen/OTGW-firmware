---
id: TASK-3832
title: >-
  OTGW32: a cable that is back without an address gets one restart before the
  emergency network opens
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-24T18:45:36Z'
updated_date: '2026-12-24T20:14:59Z'
field_updated_at:
  content: '2026-12-24T20:14:59.334Z'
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
- [ ] #1 Red then green: cable out 40 s and back, no address, stored WiFi out of reach: no access point, a chip reset after 60 s, one restart, and the access point after that restart
- [ ] #2 Red then green: cable out 20 s and back, no WiFi stored: the portal opens while the cable is out, and the restart comes about 2 minutes after its return
- [ ] #3 Red then green: the cable is judged unstable (three losses in 30 s) with the link up and no address: no portal before the restart
- [ ] #4 Red then green: low memory, so no chip reset: the restart comes at 3 minutes. Memory back at 2.5 minutes: no late reset, the same restart
- [ ] #5 After the restart no address for 24 simulated hours: no further restart
- [ ] #6 WiFi attempts run out while the chip reset runs, and after a reset that left the driver stopped: no access point before the restart; the test is red on a version that takes the link as it reads
- [ ] #7 The address comes back while the emergency network waits: it does not open, and the gateway is back on the cable. With a link that keeps dropping it opens after 3 minutes
- [ ] #8 Cable stays out: the emergency network opens at the times of today, no restart
- [ ] #9 Address or WiFi comes back during the wait, also just before the restart: no restart
- [ ] #10 Count at 3, or a board that may not restart: the emergency network opens at once
- [ ] #11 A device on the portal: the restart waits until 60 s after it has left
- [ ] #12 Field: a tester on a public beta with this change pulls the cable for 10 s and for 1 minute, and the counters are read back and quoted in the notes. The test bench has no gateway with a cable
- [ ] #13 A DHCP address that is lost while the link stays up counts as "no address" at the next check, also on the cable; a fixed address works as before; an address that is gone for one check only causes no chip reset and no restart. The first is red on the code of beta.855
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
<!-- SECTION:NOTES:END -->

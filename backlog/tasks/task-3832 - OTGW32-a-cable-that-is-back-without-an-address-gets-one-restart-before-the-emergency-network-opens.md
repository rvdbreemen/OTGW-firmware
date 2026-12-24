---
id: TASK-3832
title: >-
  OTGW32: a cable that is back without an address gets one restart before the
  emergency network opens
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-24T18:45:36Z'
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

The rule is ADR-400, status Proposed on 2026-12-24 (first text in 7b2488515 and 84df28079). When the cable has worked since the last start, is back in and gets no address, the gateway first resets the network chip after 60 s, then restarts once, and only after that restart opens the emergency network (the setup portal, or the access point when a WiFi network is stored). The conditions, the times and the exceptions in the ADR are choices of the architect and were not put to Robert yet. That includes the case of a cable that is really out: no link means no restart, and the emergency network opens as today.

Build it only after ADR-400 is Accepted; when its text changes before that, the criteria below follow it. Order: after beta.862 and TASK-3831. Owner: otgw-dev. It belongs to TASK-3740.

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
<!-- AC:END -->

---
id: TASK-3834
title: >-
  An OTGW32 on a cable that loses its address before the first check of the
  router acts on it
status: To Do
assignee: []
created_date: '2026-12-24T21:37:00Z'
updated_date: '2026-12-29T23:26:21Z'
field_updated_at:
  content: '2026-12-29T23:26:21.822Z'
labels:
  - network
  - otgw32
milestone: 2.1.0
dependencies: []
references:
  - TASK-3832
  - TASK-3740
  - ADR-364
priority: medium
ordinal: 3790000
workflow_history:
  - at: '2026-12-24T21:37:03Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 22:34 on 2026-12-24: "7 ja", on a new task for 2.0.1 about an OTGW32 on a cable that loses its address in the first minute while the link stays up.

Found by otgw-architect by reading, not run, no user report. Line numbers are of commit 50006e66e (beta.868).

The gateway (OTGW32) runs on the cable. The link stays up, but the address is gone (for example a lost DHCP lease). Normally it acts after about 8 minutes. In two cases it never acts, and stays on the cable without an address until somebody pulls the cable or the power. A stored WiFi network is not tried, and the setup network does not open.

1. The address goes before the router has answered for the first time. The first question is asked 60 s after the cable is in use.
2. The router never answers ping or ARP. ADR-399 accepts this for a silent router ("does nothing, as today"). That text does not speak about an address that is gone.

The heating control does not depend on the network; I did not check that again for this note.

The code places, the way to show it on the old code and an idea for a repair are in OTGW-field-data/_comms/cable-address-lost-before-first-check_2026-12-24.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The host test shows on the old code: address lost 20 s after the start on the cable, link up, 30 minutes: still on the cable, no restart, no WiFi. The same with a router that never answers and an address lost after 10 minutes
- [ ] #2 On the repair the gateway takes the existing steps (chip reset, stored WiFi, counted restart) after about 8 minutes in both cases
- [ ] #3 A router that restarts and gives the address back within 8 minutes causes no restart of the gateway
- [ ] #4 A gateway with a fixed address, and a router that answers, behave as before
- [ ] #5 An ADR amends ADR-364, because a check that is not armed does nothing today
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->

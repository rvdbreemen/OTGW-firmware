---
id: TASK-3847
title: Keep the log of the network chip and the cable over a restart and a power cut
status: To Do
assignee: []
created_date: '2026-12-25T06:42:40Z'
updated_date: '2026-12-29T23:26:22Z'
field_updated_at:
  labels: '2026-12-25T06:45:17.585Z'
  content: '2026-12-29T23:26:22.974Z'
labels:
  - network
  - otgw32
milestone: 2.1.0
dependencies: []
references:
  - TASK-3740
  - ADR-364
  - ADR-372
priority: medium
ordinal: 3803000
workflow_history:
  - at: '2026-12-25T06:42:43Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Wish of a tester with an OTGW32 on a cable, 25 December 2026. After a hang of the cable they want to restart the gateway and still be able to read what happened to the network chip.

Now eth_dead_first, eth_dead_latest and eth_dead_chip survive (LinkDeadRecord.h, at most 3 records per boot), but eth_chip_log and eth_link_log are only in memory. This was read in the code of beta.855.

Robert, interactive, 2026-12-25, about 07:41: "2.0.1 (Recommended)". The gateway writes the last lines only when it decides itself that the cable is dead.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After the gateway has decided that the cable is dead, device/info still shows the last lines of the chip log and the cable log after a restart and after a power cut, marked as old
- [ ] #2 The number of writes to flash per day has a limit, named in the notes with the reason
- [ ] #3 A host test shows it red on the old code and green on the new code
- [ ] #4 The free memory and the size of the image are measured before and after
- [ ] #5 The gateway writes the last lines only when it decides itself that the cable is dead
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->

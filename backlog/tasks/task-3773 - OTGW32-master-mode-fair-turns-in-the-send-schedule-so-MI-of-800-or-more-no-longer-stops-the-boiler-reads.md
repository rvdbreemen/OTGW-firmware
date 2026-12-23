---
id: TASK-3773
title: >-
  OTGW32 master mode: fair turns in the send schedule, so MI= of 800 or more no
  longer stops the boiler reads
status: To Do
assignee: []
created_date: '2026-12-23T17:48:36Z'
labels:
  - ot-direct
  - firmware
milestone: 2.0.0
dependencies: []
priority: high
type: bug
ordinal: 3732000
workflow_history:
  - at: '2026-12-23T17:49:14Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-23 18:48, interactive: "ja, maak de twee taken voor het zendplan aan". Step 1 of OTGW-field-data/_comms/plan-slow-sending_2026-12-23.md. Defect: MsgID 0 goes first whenever 800 ms passed (OTDirect.ino:2842-2848), so from MI=800 up nothing else in the table is sent; MsgID 25 stops, and with SAT on SAT hands back after 60 s. Shown on the host with the real scheduleMasterRequest(): MI=795 reads MsgID 25 29 times in 600 s, MI=800, 1000 and 1275 never. Not yet seen on a unit. Speed and intervals stay as they are today; no ADR needed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Of the entries that are due, the one with the largest age divided by its interval goes first, MsgID 0 included; the gap and the intervals are unchanged
- [ ] #2 Host test on the real scheduler: at MI=100, 795, 800, 1000 and 1275 every due entry gets its turn; red on the old code from MI=800 up, green on the fix
- [ ] #3 SAT start-up and queued commands keep today's behaviour, or the difference is named with numbers in the task notes
- [ ] #4 Static RAM does not rise above the limit of the build before it
- [ ] #5 Bench test on an OTGW32 in master mode with MI=1000: MsgID 25 is read again
- [ ] #6 The known-issue line about MI= is removed from the release notes of the first beta with the fix
<!-- AC:END -->

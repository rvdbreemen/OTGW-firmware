---
id: TASK-3918
title: >-
  Investigate: an OTGW32 counted itself as connected to WiFi for about 3 minutes
  while no ping got an answer, after a memory shortage
status: To Do
assignee: []
created_date: '2026-12-27T12:58:53Z'
updated_date: '2026-12-27T12:59:01Z'
field_updated_at:
  content: '2026-12-27T12:59:01.384Z'
labels:
  - wifi
  - bug
milestone: 2.0.1
dependencies: []
priority: medium
ordinal: 3874000
workflow_history:
  - at: '2026-12-27T12:58:57Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Seen once on 2026-12-27, on an OTGW32 without PSRAM with the bench-only image 2.0.0-beta.1029+6782b45, in the trial of TASK-3231. In try 6 of 21 the free heap was held under 3 KB for 60 s on purpose. After the release at 11:44:10 the gateway did not answer for 179 s. Its own record shows a WiFi outage of only 2 s, about 10 s before it answered again, with the reason GROUP_KEY_UPDATE_TIMEOUT. Until then it counted itself as connected. It came back by itself, without a restart, and the crash log is empty.

In the other five tries with a WiFi loss it answered 6 to 32 s after the release. The cause is not known. Not known either: whether the fault lies in the gateway, in the access point or in both, and whether this can happen without a memory shortage made on purpose. TASK-2916 and TASK-2911 describe states that look like it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The raw logs of try 6 (ping, telnet, USB) are laid next to those of the five other tries with a WiFi loss, on one time line, and the notes say what differs
- [ ] #2 The notes say what the WiFi supervisor did in those 179 s, with the lines of the log and the place in the code: which check ran, what it found, and why it did or did not act
- [ ] #3 The fault is made again at least once, or the notes say how many tries were made without seeing it
- [ ] #4 The notes name the cause with its evidence, or say plainly that it is not found and what was ruled out
- [ ] #5 When a repair is needed, it is proposed to Robert as its own task; this task changes no firmware
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, answer read back from the session log of 2026-12-27 12:56 UTC: "Onderzoekstaak 2.0.1 (Recommended)". The option said: recorded now and looked into later; it does not block stable.

Raw data: OTGW-field-data/bench-unit2/1029/h (holds.jsonl, ping.log, telnet.raw, usb.local.log, steps.log) and holds.out. The files can hold network data: do not copy them into the public repo.
<!-- SECTION:NOTES:END -->

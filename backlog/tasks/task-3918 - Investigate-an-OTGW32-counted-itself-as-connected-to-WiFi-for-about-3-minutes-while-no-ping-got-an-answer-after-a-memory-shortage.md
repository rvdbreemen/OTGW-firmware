---
id: TASK-3918
title: >-
  Investigate: an OTGW32 counted itself as connected to WiFi for about 3 minutes
  while no ping got an answer, after a memory shortage
status: To Do
assignee: []
created_date: '2026-12-27T12:58:53Z'
updated_date: '2026-12-29T23:26:19Z'
field_updated_at:
  content: '2026-12-29T23:26:19.331Z'
labels:
  - wifi
  - bug
milestone: 2.1.0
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

More data, 2026-12-27, an Original OTGW with an ESP32-S3 module (PSRAM), the same image beta.1029+6782b45, 14:04 to 16:17: WiFi was lost in 20 of 21 holds, and the gateway answered again 10 to 252 s after the release. So it is not only the OTGW32, and it is not rare after a memory shortage made on purpose. Reason in 16 holds GROUP_KEY_UPDATE_TIMEOUT, in 4 NOT_AUTHED. No restart, crash log empty.

Observation by otgw-docs from the release times in holds.out and back_s in holds.jsonl: on the Original OTGW all 20 returns fall between 2 min 09 s and 2 min 14 s after a whole five minutes on the clock (14:07:09, 14:12:10, 14:22:09, 14:32:12 and so on), whatever the moment of the release. The return after try 6 on the OTGW32, 11:47:09, and after try 19, 13:07:07, fall at the same place within about 2 s; the four others on that board do not (tries 1, 9, 16 and 20). So something that comes every 5 minutes seems to end the state, and the length of the silence then only depends on when the release falls in those 5 minutes.

Guess, not checked: the access point renews the group key every 5 minutes, the gateway does not answer that, and the access point then ends the connection, after which the gateway connects again. The setting and the log of the access point can confirm or refute this. It does not explain why the gateway gets no traffic through from the release until that moment. Evidence: OTGW-field-data/bench-63/1029 (holds0.out, holds.out, h0 and h) and bench-unit2/1029.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->

---
id: TASK-3826
title: 'Web UI: the Home page keeps showing a room temperature that has ended'
status: To Do
assignee: []
created_date: '2026-12-24T18:03:24Z'
updated_date: '2026-12-24T18:35:40Z'
field_updated_at:
  content: '2026-12-24T18:35:40.270Z'
labels:
  - webui
milestone: 2.0.1
dependencies:
  - TASK-3771
priority: low
ordinal: 3782000
workflow_history:
  - at: '2026-12-24T18:03:28Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session at 18:54 on 2026-12-24: "Later, in 2.0.1". The option said that 2.0.0 comes out with this as a known issue.

On an OTGW32 without a thermostat, with SAT not supplying the room temperature, a room temperature sent over MQTT ends 5 minutes after the last message once TASK-3771 is in. The gateway then reports no value. The Home page keeps the last value until a reload or a visit to Monitor > Values. The graph does see the dropout. Up to 2.0.0-beta.855 the gateway has no time limit on this path, so there the value does not end at all.

Where (src/OTGW-firmware/data/v2.js, line numbers of beta.855): applyOtmonToModel() (6939) sets the room, but otmonTick() (6960) asks for that answer only while Monitor > Values is visible, in PS=1 mode, or until the first answer. Home gets the room from the live MsgID 24 frames (3099), and those stop. graphRoomLost() (4268) already knows the age, from model.roomAt.

How to reproduce: OTGW32 with TASK-3771, no thermostat, SAT off. Open Home. Send one room temperature over MQTT and wait more than 5 minutes. Home still shows it.

Found by reading the code, by a second reader and lane-1x on 2026-12-24. Not measured in a browser or on a unit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An open Home page shows no room temperature once it has ended, without a reload, and shows a new value when it comes in
- [ ] #2 A room temperature that a thermostat or SAT keeps supplying stays visible
- [ ] #3 The page makes no more requests than today while Home is open, or the notes give the reason and the count
- [ ] #4 A page test is red on the code before the change and green after it
- [ ] #5 The release notes of the build that carries the change no longer list this as a known issue
<!-- AC:END -->

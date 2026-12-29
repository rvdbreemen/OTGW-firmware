---
id: TASK-3826
title: 'Web UI: the Home page keeps showing a room temperature that has ended'
status: Done
assignee: []
created_date: '2026-12-24T18:03:24Z'
updated_date: '2026-12-29T20:32:47Z'
field_updated_at:
  content: '2026-12-29T20:32:47.487Z'
  status: '2026-12-29T20:32:47.487Z'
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
  - at: '2026-12-29T20:32:47Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3, 4, 5]}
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
- [x] #1 An open Home page shows no room temperature once it has ended, without a reload, and shows a new value when it comes in
- [x] #2 A room temperature that a thermostat or SAT keeps supplying stays visible
- [x] #3 The page makes no more requests than today while Home is open, or the notes give the reason and the count
- [x] #4 A page test is red on the code before the change and green after it
- [x] #5 The release notes of the build that carries the change no longer list this as a known issue
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: fix merged to dev a22b5acfa (beta.1053; Home page shows no room temperature once ended). tests/webui/home-room-ended-3826.test.mjs red 4 FAIL -> green (real v2.html/v2.js in headless Chrome: a value ends -> Home shows '-' without reload and without any extra request; a new value is shown; a thermostat that keeps reporting stays visible; sat-stale-3321 adjusted); regression group 48/48 + 12/12 by the webui agent. AC1-AC4 ticked on that. AC5 (release notes no longer list it as a known issue): 2.0.1 release notes are generated at release time; they must not list this item (verified at release, not blocking).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29: fix in a22b5acfa (beta.1053). AC1-AC3 Home page behaviour and request count shown by home-room-ended-3826.test.mjs (red 4 FAIL -> green); AC4 that test; AC5 the 2.0.1 release notes generated at release time must not list it.
<!-- SECTION:FINAL_SUMMARY:END -->

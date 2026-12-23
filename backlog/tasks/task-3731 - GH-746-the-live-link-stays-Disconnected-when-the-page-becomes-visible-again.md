---
id: TASK-3731
title: 'GH-746: the live link stays Disconnected when the page becomes visible again'
status: To Do
assignee: []
created_date: '2026-12-23T09:12:50Z'
labels:
  - github
  - rc2-blocker
milestone: 2.0.0
dependencies: []
ordinal: 3698000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub https://github.com/rvdbreemen/OTGW-firmware/issues/746. On an iPhone the live link shows "Disconnected" for a while after a lock or app switch, although the device is healthy.
Reading: the visibility handler in data/v2.js never looks at the WebSocket, and the live link state is only set by the 15 s health poll.
Facts, repair and red tests: OTGW-field-data/_comms/webui_reading_746_747_2026-12-23.md (code read on origin/dev 09389545a; nothing run, no reproduction).
Robert, typed 2026-12-23 10:05: "Ja, je mag #746 ben #747 na rc1 oppakken, maar voor rc2 afronden."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test on the real page code (data/v2.js) is red before the repair and green after: on becoming visible with no socket and no paused reconnect there is exactly one connect, none while paused or connecting, and onopen shows the live link without waiting for a health poll
- [ ] #2 Screenshot of the live link state before and after, with synthetic data
- [ ] #3 python evaluate.py --quick shows no new FAIL
- [ ] #4 The OTGW Classic, which serves the same v2.js, is repaired as well
- [ ] #5 A reply is posted in GitHub #746 once the repair is in a public beta
<!-- AC:END -->

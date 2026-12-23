---
id: TASK-3731
title: 'GH-746: the live link stays Disconnected when the page becomes visible again'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T09:12:50Z'
updated_date: '2026-12-23T19:11:58Z'
field_updated_at:
  content: '2026-12-23T19:11:58.502Z'
labels:
  - github
  - rc2-blocker
milestone: 2.0.0
dependencies: []
ordinal: 3698000
workflow_history:
  - at: '2026-12-23T19:11:58Z'
    checked: {ac: [4]}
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
- [x] #1 A test on the real page code (data/v2.js) is red before the repair and green after: on becoming visible with no socket and no paused reconnect there is exactly one connect, none while paused or connecting, and onopen shows the live link without waiting for a health poll
- [ ] #2 Screenshot of the live link state before and after, with synthetic data
- [x] #3 python evaluate.py --quick shows no new FAIL
- [x] #4 The OTGW Classic, which serves the same v2.js, is repaired as well
- [ ] #5 A reply is posted in GitHub #746 once the repair is in a public beta
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-webui 2026-12-23, lane/webui-rc2, not pushed. Cause confirmed in code: the visibilitychange handler never touched the socket and CONN.ws.s was set only by the 15 s health poll. Repair in data/v2.js: wsShow() on becoming visible (resets the backoff step, connects at once when there is no socket, nothing while paused or while a socket is connecting or closing); renderLiveLink() from onopen and onclose. New test tests/webui/ws-show-reconnect-3731.test.mjs: 3 of 4 red on the old v2.js (the paused case is a guard), 4 of 4 green after. evaluate.py --quick: ✓ Passed: 111 ✗ Failed: 0 . AC2 screenshots and AC4 (same v2.js serves the Classic) wait for the Chrome run. Not tested on an iPhone.

AC4, otgw-bench-tester 2026-12-23 20:08-20:11: PASS on .63 (OTGW Classic with ESP32-S3 module), 2.0.0-beta.774+32c9fd5, page served by the unit itself. Tab hidden for 72 s with the network of the page cut: the live link was back 152 ms after the tab became visible, no Reconnect button. Five switches in 49 s with a dropped socket each time: link open, no Reconnect button, 0 js errors, 0 answers in the 5xx range. Desktop headless Chrome with an emulated visibility change; not tested on a phone. The red run on the beta.767 page was on .76, not on .63. Evidence: ledger 2.0.0-beta.774+32c9fd5, OTGW-field-data/bench-774/hide_63_774.out.
<!-- SECTION:NOTES:END -->

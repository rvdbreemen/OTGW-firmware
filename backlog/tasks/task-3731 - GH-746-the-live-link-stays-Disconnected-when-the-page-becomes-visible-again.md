---
id: TASK-3731
title: 'GH-746: the live link stays Disconnected when the page becomes visible again'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T09:12:50Z'
updated_date: '2026-12-27T10:56:13Z'
field_updated_at:
  status: '2026-12-24T01:23:45.706Z'
  content: '2026-12-27T10:56:13.148Z'
labels:
  - github
  - rc2-blocker
milestone: 2.0.0
dependencies: []
ordinal: 3698000
workflow_history:
  - at: '2026-12-23T19:11:58Z'
    checked: {ac: [4]}
  - at: '2026-12-23T19:18:41Z'
    from: In Progress
    status: In Review
    checked: {ac: [2, 5]}
  - at: '2026-12-24T01:23:45Z'
    from: In Review
    status: Done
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
- [x] #2 Screenshot of the live link state before and after, with synthetic data
- [x] #3 python evaluate.py --quick shows no new FAIL
- [x] #4 The OTGW Classic, which serves the same v2.js, is repaired as well
- [x] #5 A reply is posted in GitHub #746 once the repair is in a public beta
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-webui 2026-12-23, lane/webui-rc2, not pushed. Cause confirmed in code: the visibilitychange handler never touched the socket and CONN.ws.s was set only by the 15 s health poll. Repair in data/v2.js: wsShow() on becoming visible (resets the backoff step, connects at once when there is no socket, nothing while paused or while a socket is connecting or closing); renderLiveLink() from onopen and onclose. New test tests/webui/ws-show-reconnect-3731.test.mjs: 3 of 4 red on the old v2.js (the paused case is a guard), 4 of 4 green after. evaluate.py --quick: ✓ Passed: 111 ✗ Failed: 0 . AC2 screenshots and AC4 (same v2.js serves the Classic) wait for the Chrome run. Not tested on an iPhone.

AC4, otgw-bench-tester 2026-12-23 20:08-20:11: PASS on .63 (OTGW Classic with ESP32-S3 module), 2.0.0-beta.774+32c9fd5, page served by the unit itself. Tab hidden for 72 s with the network of the page cut: the live link was back 152 ms after the tab became visible, no Reconnect button. Five switches in 49 s with a dropped socket each time: link open, no Reconnect button, 0 js errors, 0 answers in the 5xx range. Desktop headless Chrome with an emulated visibility change; not tested on a phone. The red run on the beta.767 page was on .76, not on .63. Evidence: ledger 2.0.0-beta.774+32c9fd5, OTGW-field-data/bench-774/hide_63_774.out.

AC2: screenshots at 375 px with synthetic data, 1.5 s after the page returns from 18 s in the background with the socket lost: before = live link down, 1 connection issue; after = All systems connected, socket open. OTGW-field-data/_builds/artifacts-772-8eac85405/shots/3731-*.png and before.log/after.log. The WebSocket in this run is simulated.

2026-12-23, finding after beta.772 (webui test sweep): tests/webui/home-status-states.test.mjs is red, 1 of 6. Before the first /v2/health answer the header says '1 connection issue' instead of 'checking…' when the live socket fails, because setLiveLink() now writes the live link state on every socket change; before, only the health handler set a link to down. Old versus new, same test: page of 804e631b2 (before 3731) green, a2f24aafd (3731) and 8eac85405 (772) red. With a health answer at once and the socket down all three pages end on the same text. The message goes away when the live socket opens (about 5 s, second try) and not by the health answer. Simulated socket, not seen on a gateway. Evidence: OTGW-field-data/_builds/artifacts-b2b/tests-ui-rc2-20261223/ab3731.log. Coordinator: no blocker for the public beta; the fix goes into 776 (before the first health answer the header says 'checking…', also with the live link down; immediate update after that), the test stays unchanged.

AC5: reply posted 2026-12-23 with the public beta.774, read back: https://github.com/rvdbreemen/OTGW-firmware/issues/746#issuecomment-8005452473. AC4 was tested with headless Chrome on the laptop, not on a phone; the reply asks the reporter to try it on their iPhone.

In Review, not Done: this repair made the header show '1 connection issue' before the first health answer (finding above). The fix is in beta.776, which is not on dev yet. All five criteria have their evidence. The GitHub issue stays open until the reporter answers.

GitHub #746 is closed now, on the decision of Robert, interactive in the coordinator session, 2026-12-27, 11:46: "Nu al bij beta/RC". That is before the stable release: the repair is in v2.0.0-beta.1017 (RC4). The reply thanks the reporter, names the beta and says that the issue can be opened again. This replaces the line in the Final Summary that the issue stays open until the reporter answers. The question to Robert called this issue "grotendeels" (for the most part) in RC4.

Closed on 2026-12-27 at 11:48. Not built from the suggestion of the reporter, and said so in the closing reply: while the page is still connecting, the status shows "Disconnected" and not "connecting". No task for it.

Robert, 2026-12-27, 11:53: "Maak er taken van." The part that was not built is now TASK-3914.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The live link comes back at once when a tab or phone browser becomes visible again. Before, the page waited for its reconnect timer and showed a Reconnect button.

Evidence per criterion:
- AC1: tests/webui/ws-show-reconnect-3731.test.mjs, 3 of 4 red on the old page (the fourth is a guard), 4 of 4 green after.
- AC2: screenshots before and after with synthetic data, OTGW-field-data/_builds/artifacts-772-8eac85405/shots/3731-*.png. The WebSocket in that run is simulated.
- AC3: evaluate.py --quick, 0 failed.
- AC4: bench-tester on the OTGW Classic with ESP32-S3 module. beta.774: link back 152 ms after 72 s hidden. beta.776: 93 ms, five switches in 49 s, no Reconnect button, 0 js errors.
- AC5: reply in GitHub #746, issuecomment-8005452473, with public beta.774.

Follow-up in beta.776 (0cb36fcca): the repair made the header say "1 connection issue" before the first health answer. It says "checking…" again until then. home-status-states.test.mjs was 1 of 6 red on beta.772 and is 6 of 6 green on 776; the bench-tester saw the same on the unit.

Not verified: a real phone. The reporter of #746 has not answered yet, and the issue stays open until then.
<!-- SECTION:FINAL_SUMMARY:END -->

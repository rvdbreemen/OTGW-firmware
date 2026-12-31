---
id: TASK-3914
title: >-
  Web UI: the live link shows "connecting" while the page connects, not
  "Disconnected"
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-27T10:55:57Z'
updated_date: '2026-12-31T07:35:00Z'
labels:
  - webui
  - github
milestone: 2.1.0
dependencies: []
references:
  - 'https://github.com/rvdbreemen/OTGW-firmware/issues/746'
priority: medium
ordinal: 3870000
field_updated_at:
  content: '2026-12-27T13:09:16.079Z'
workflow_history:
  - at: '2026-12-27T10:56:04Z'
    status: To Do
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3731, from the third suggestion in https://github.com/rvdbreemen/OTGW-firmware/issues/746: "Show 'connecting' instead of 'Disconnected' until the first attempt has ended." The closing reply in the issue says that this is not built yet.

Today setLiveLink() in data/v2.js (line 3678 on origin/dev 441cfabca) knows only two states: an open socket is connected, and everything else is disconnected. So a normal page load can show a fault that is none. Read in the code, not reproduced.

Robert, typed in the coordinator session, 2026-12-27: "Maak er taken van." (11:53) and then "Voeg ze in RC5" (11:54, passed on by the coordinator). Milestone 2.0.0, in RC5, by otgw-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test on the real page code (data/v2.js) is red before the change and green after: from the page load, and from the return to the page, until the first attempt has ended, the live link says that it is connecting and does not count as a connection issue
- [ ] #2 When that attempt fails, or an open link drops, the live link shows disconnected and counts as a connection issue, as today; a paused link keeps its own text. A test shows it
- [ ] #3 The text is there in all five languages, and the state is one of those in ADR-155, or ADR-155 is amended first
- [ ] #4 Screenshot of the connection page while connecting, before and after, with synthetic data
- [ ] #5 The tests of TASK-3731 still pass and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-webui, 2026-12-27: built. The first attempt after the page opens or comes back on screen has the state unknown with the text "connecting"; it is no connection issue. The ADR-155 amendment is Proposed.

Evidence, 12:04: node --test tests/webui/ws-show-reconnect-3731.test.mjs on the new page 11 of 11; on the page of 01d12e2b5 3 of 11 red (the three new cases). It runs the real code of v2.js with a fake WebSocket, not a browser and not a phone.

otgw-webui, 2026-12-27, beta.1040: repair of the three points that otgw-dev-2 found in beta.1036. Back on screen with a socket that looks open but is dead, or while an attempt runs, the live link shows "connecting" at once, not only after onclose. While the live link connects the bar at the top shows "checking", never "All systems connected"; a fault in another part still counts.

Evidence: ws-show-reconnect-3731 15 of 15, with the real renderConnStrip(); on the page of beta.1037 the three new cases are red. connection-states-3914 (Chrome, 13:47) 4 of 4, on the page of beta.1037 red. hidden-tab-keeps-data-3854 11 of 11, poll-spread-hidden 6 of 6. evaluate.py --quick 115 passed, 0 failed. Not tested on a phone.

2026-12-31 07:35 assigned to Claude-webui (light web work); milestone set to 2.1.0 (was 2.0.0, which is released).
<!-- SECTION:NOTES:END -->

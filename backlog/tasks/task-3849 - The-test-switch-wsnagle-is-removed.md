---
id: TASK-3849
title: The test switch wsnagle is removed
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-25T06:45:20Z'
updated_date: '2026-12-26T02:32:34Z'
field_updated_at:
  status: '2026-12-26T02:32:34.782Z'
  content: '2026-12-26T02:32:34.782Z'
labels:
  - memory
  - cleanup
milestone: 2.0.0
dependencies: []
references:
  - ADR-267
  - TASK-2999
priority: low
ordinal: 3805000
workflow_history:
  - at: '2026-12-25T06:45:22Z'
    status: To Do
  - at: '2026-12-26T02:32:34Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The firmware has a test switch, wsnagle, that turns on Nagle (joining small packets) for the live connection of the web page. It is off by default. It was made for the test of TASK-2999 and has no use since ADR-267 was rejected.

Robert, interactive, 2026-12-25, about 07:43: "Nu in 2.0.0".

Nothing changes for a user: the live connection stays without Nagle, as it is now. The MQTT connection keeps its own setting (ADR-266).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The switch wsnagle, its state and its place in the diagnostics of the REST API are gone from the firmware; git grep finds the name only in history: ADR-267, TASK-2999, this task and published release notes
- [ ] #2 A test shows that the firmware never turns Nagle on for the live connection of the web page; the test of the old switch is removed or rewritten
- [ ] #3 Image size and static RAM are measured against the build before it
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Remove the telnet switch wsnagle, its state and the counter in the diagnostics; keep the behaviour of today: no Nagle on the live connection.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Landed as beta.936. The no-delay setting comes from ESPAsyncWebServer (WebServer.cpp:112, _server.setNoDelay(true)); our own firmware calls setNoDelay(false) only for the debug telnet (TASK-1333). Host test: 2 of 3 red on the old code, 3 of 3 green. Evidence OTGW-field-data/_evidence/task-3849/.
<!-- SECTION:NOTES:END -->

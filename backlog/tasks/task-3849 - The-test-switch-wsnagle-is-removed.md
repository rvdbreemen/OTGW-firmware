---
id: TASK-3849
title: The test switch wsnagle is removed
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-25T06:45:20Z'
updated_date: '2026-12-26T09:55:05Z'
field_updated_at:
  status: '2026-12-26T09:55:05.417Z'
  content: '2026-12-26T09:55:05.418Z'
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
  - at: '2026-12-26T09:55:05Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The firmware has a test switch, wsnagle, that turns on Nagle (joining small packets) for the live connection of the web page. It is off by default. It was made for the test of TASK-2999 and has no use since ADR-267 was rejected.

Robert, interactive, 2026-12-25, about 07:43: "Nu in 2.0.0".

Nothing changes for a user: the live connection stays without Nagle, as it is now. The MQTT connection keeps its own setting (ADR-266).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The switch wsnagle, its state and its place in the diagnostics of the REST API are gone from the firmware; git grep finds the name only in history: ADR-267, TASK-2999, this task and published release notes
- [x] #2 A test shows that the firmware never turns Nagle on for the live connection of the web page; the test of the old switch is removed or rewritten
- [x] #3 Image size and static RAM are measured against the build before it
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Remove the telnet switch wsnagle, its state and the counter in the diagnostics; keep the behaviour of today: no Nagle on the live connection.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Landed as beta.936. The no-delay setting comes from ESPAsyncWebServer (WebServer.cpp:112, _server.setNoDelay(true)); our own firmware calls setNoDelay(false) only for the debug telnet (TASK-1333). Host test: 2 of 3 red on the old code, 3 of 3 green. Evidence OTGW-field-data/_evidence/task-3849/.

Criterion 1, git grep on dev: no hit in src/. The name is left in ADR-267 and its line in ADR-INDEX.json, TASK-2954, TASK-2999, this task, the CHANGELOG, the notes of beta.736 and in two tests that check that the switch is gone.

Size, measured on the full build of beta.944 against beta.934, the eight RC3 tasks together: image 2365728 B, the same; static RAM 221020 B, 768 B lower.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The switch wsnagle and its counter are gone. #1: git grep, places in the notes. #2: test_ws_no_nagle_3849.py, 2 of 3 red on the old code, 3 of 3 green. #3: sizes in the notes. Commit 3388d9555.
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-3849
title: The test switch wsnagle is removed
status: To Do
assignee:
  - '@otgw-heap'
created_date: '2026-12-25T06:45:20Z'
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

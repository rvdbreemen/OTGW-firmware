---
id: TASK-3778
title: >-
  Web page: Running now: Master stays until a reload after a switch to gateway
  mode
status: To Do
assignee: []
created_date: '2026-12-23T18:23:34Z'
labels:
  - webui
  - ot-direct
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3737000
workflow_history:
  - at: '2026-12-23T18:25:13Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, vier in 2.0.0 (Recommended)". Found by reading origin/dev deb2301e3, not reproduced yet. Seen on the bench on .76 with 774: after Save settings the open page keeps the text Running now: Master until it is loaded again. Work for otgw-webui; may go with the page part of TASK-1728.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An open page shows the running mode within one normal refresh after a switch, without a reload
- [ ] #2 A web test is red on the old page and green on the fix; before and after screen
<!-- AC:END -->

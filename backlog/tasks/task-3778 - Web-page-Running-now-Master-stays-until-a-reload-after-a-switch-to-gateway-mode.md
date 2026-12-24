---
id: TASK-3778
title: >-
  Web page: Running now: Master stays until a reload after a switch to gateway
  mode
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T18:23:34Z'
updated_date: '2026-12-23T22:51:32Z'
field_updated_at:
  status: '2026-12-23T22:51:32.215Z'
  assignee: '2026-12-23T22:51:32.215Z'
  content: '2026-12-23T22:51:32.215Z'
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
  - at: '2026-12-23T22:51:32Z'
    from: To Do
    status: In Progress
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

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Cause, read in v2.js at 7d1b2071a: setOtdMode() gets the new mode every 15 s (fetchConn, then fetchOtdStatus), but it redraws only the connection map and strip. The Running now line is made once by otdRunningNote(), when the settings row is drawn. Plan: (1) failing test first on the real page; (2) when the mode changes, replace only that line and its button in the open row, so the choice that is not saved yet and the focus stay; (3) drop the Switch to mark when the bus already runs the stored mode by itself, as fetchSettings() does; (4) no redraw while the mode is the same. The texts and states of TASK-1728 are not part of this. The lane of TASK-1728 (6e16cfadb) does not touch v2.js, compared 2026-12-23.
<!-- SECTION:PLAN:END -->

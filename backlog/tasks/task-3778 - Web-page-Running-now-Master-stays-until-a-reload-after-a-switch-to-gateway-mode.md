---
id: TASK-3778
title: >-
  Web page: Running now: Master stays until a reload after a switch to gateway
  mode
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T18:23:34Z'
updated_date: '2026-12-24T12:56:49Z'
field_updated_at:
  status: '2026-12-24T12:56:49.152Z'
  assignee: '2026-12-23T22:51:32.215Z'
  content: '2026-12-24T12:56:49.152Z'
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
  - at: '2026-12-24T12:56:48Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-24T12:56:49Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, vier in 2.0.0 (Recommended)". Found by reading origin/dev deb2301e3, not reproduced yet. Seen on the bench on .76 with 774: after Save settings the open page keeps the text Running now: Master until it is loaded again. Work for otgw-webui; may go with the page part of TASK-1728.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An open page shows the running mode within one normal refresh after a switch, without a reload
- [x] #2 A web test is red on the old page and green on the fix; before and after screen
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Cause, read in v2.js at 7d1b2071a: setOtdMode() gets the new mode every 15 s (fetchConn, then fetchOtdStatus), but it redraws only the connection map and strip. The Running now line is made once by otdRunningNote(), when the settings row is drawn. Plan: (1) failing test first on the real page; (2) when the mode changes, replace only that line and its button in the open row, so the choice that is not saved yet and the focus stay; (3) drop the Switch to mark when the bus already runs the stored mode by itself, as fetchSettings() does; (4) no redraw while the mode is the same. The texts and states of TASK-1728 are not part of this. The lane of TASK-1728 (6e16cfadb) does not touch v2.js, compared 2026-12-23.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24 otgw-docs: AC1 and AC2 are met. tests/webui/otd-mode-note-follows-3778.test.mjs on the real page in headless Chrome with a stand-in gateway: red on the old page (0 of 1), green on the new one (1 of 1), and green on eab86695c (RC2). The line "Running now: Master" goes away and comes back within one refresh of 15 s, without a reload; unsaved choices stay. Screens before and after, looked at: OTGW-field-data/_builds/artifacts-b2b/tests-3778/shots-old and shots-new. Commit 5e07b5a9e (beta.832).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The open settings page follows the running OT-Direct mode. The line "Running now: Master" and its button go away within one refresh after the switch, without a reload, and choices that are not saved yet stay. Commit 5e07b5a9e (beta.832), public in 2.0.0-beta.835 (RC2).

AC1 and AC2: tests/webui/otd-mode-note-follows-3778.test.mjs, the real page in headless Chrome: 0 of 1 on the old page, 1 of 1 on the new one, 1 of 1 on eab86695c. Logs red.log and green.log and the screens before and after are in OTGW-field-data/_builds/artifacts-b2b/tests-3778.

Not tested: a real mode switch on a unit; the test uses a stand-in gateway. No waiver. Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->

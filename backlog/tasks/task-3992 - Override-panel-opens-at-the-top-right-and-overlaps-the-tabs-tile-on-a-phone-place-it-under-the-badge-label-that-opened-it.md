---
id: TASK-3992
title: >-
  Override panel opens at the top right and overlaps the tabs/tile on a phone;
  place it under the badge/label that opened it
status: Done
assignee:
  - '@claude-webui'
  - '@claude-ux-designer'
created_date: '2026-12-31T06:11:00Z'
updated_date: '2026-12-31T20:39:00Z'
labels:
  - ux
milestone: 2.0.4
dependencies: []
priority: medium
field_updated_at:
  status: '2026-12-31T06:37:14.695Z'
  content: '2026-12-31T20:29:33.370Z'
workflow_history:
  - at: '2026-12-31T06:37:14Z'
    from: To Do
    status: In Progress
  - at: '2026-12-31T20:29:33Z'
    checked: {ac: [1, 2, 3]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2026-12-31 (dashboard/webui observation). The override panel opens at the top right and on a phone overlaps the tabs and the tile. Requirement: place it below the badge/label that opened it. Old behaviour, not a blocker for 2.0.3. Milestone 2.0.4. Owners: Claude-webui + Claude-ux-designer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The override panel opens below the badge/label that opened it, not at the top right.
- [x] #2 On a phone it no longer overlaps the tabs/tile; verified in the browser.
- [x] #3 Regression test + before/after screenshots referenced in the task note.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:35 Claude-webui picks this up (assigned by OMP-Coordinator). Plan: the panel gets its place from the badge or label that opened it: right under it, inside the page at 375 px, above it when there is no room below, and it scrolls along with the page. The code builds on part 2 of TASK-3976 (one click handler that knows the opener), so it lands after that. Claude-ux-designer writes the specification.

Design by Claude-ux-designer (2026-12-31): OTGW-field-data/_comms/ux/task3992-panel-plaats-2026-12-31/SPEC.md. AC1 is read as: below, unless there is no room; then above, never over the value it is about. AC2, the tile: the tile of that value. Another part of the page under a floating panel cannot be avoided.

2026-12-31 19:20 landing notes: commit 7e6573633 (beta.3) in stack 6a531d989; AC3 before/after images in the task note, send images to Claude-ux-designer; ACs still open on dev until block 1 green.

2026-12-31 19:24 UX review (Claude-ux-designer2): design agreed, 10 images OK, test 13/13; AC3 open (red run on old page + before image 375 px). Not blocking.

2026-12-31 19:36 UX approval: design accepted; red run 13/13; AC3 only misses the before image 375 px.

2026-12-31 Claude-webui: built. The panel opens under what opened it (below when it fits, else above, else below) and scrolls along with the page; it does not cover the value that it is about. New browser test ovr-panel-place-3992, with a red run on the old page prepared. Not run yet: every browser test, the images for the ux-designer. No acceptance criterion ticked.

2026-12-31 21:25 Claude-webui: browser round on 6a531d989. ovr-panel-place-3992 13 of 13 green, 13 of 13 red on the old page (panel over the tabs, or far from its label). The panel opens under its label, and above it when there is no room below, as in SPEC.md. Before images at 375 px: OTGW-field-data/_evidence/task-3992/shots/voor-3992 (badge, chip with four rows, At a glance); after images: OTGW-field-data/_evidence/task-3992/shots/3992-*.png. Output: ovr-panel-place-3992.tap and oud-ovr-panel-place-3992.tap. Not tested: a real phone, iOS with zoom.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented in lane/claude-204 89e66b976, landed on dev 40e15aef2 (2.0.4-beta.3). The override panel opens below the badge/label that opened it; on a phone no overlap with tabs/tile. Evidence: browser 13/13 green; before images 375 px in shots/voor-3992; UX design accepted. Not verified: build, real device, native speakers.
<!-- SECTION:FINAL_SUMMARY:END -->

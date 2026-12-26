---
id: TASK-3728
title: OTGW32 display keeps the setup instructions while the setup portal is open
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-23T07:51:17Z'
updated_date: '2026-12-26T09:13:18Z'
field_updated_at:
  assignee: '2026-12-26T09:13:18.263Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3691000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The display loses the setup instructions while the setup portal is open (OLED.ino, loopOLED() draws the pages again after oledShowConfigMode()). Not in RC1: for 2.0.0 stable. Robert approved this task and its place (interactive, 2026-12-23 08:41, "1 ja, 2 ja."; scope rule interactive 08:42). Source: OTGW-field-data/_comms/ux/ux_walkthrough_otgw32_cable_2026-12-23.md and ux_drafts_otgw32_cable_2026-12-23.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test is red on the old code and green on the new: while the setup portal is open the display keeps the setup instructions
- [ ] #2 One look on a unit with a display confirms it
<!-- AC:END -->

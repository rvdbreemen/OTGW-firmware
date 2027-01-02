---
id: TASK-4068
title: >-
  Backend dashboard: boiler and thermostat per unit, from the maker codes in
  message IDs 2 and 3
status: In Progress
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-02 13:09'
updated_date: '2027-01-02T13:48:00Z'
labels:
  - dashboard
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 13:15 (Robert in #core-otgw-talk 1588905106122739885; 1588905452639363227 was a caption): thermostat and boiler (maker) type per unit from MsgID 2/3 (Member-ID list) in the shared data. Scope narrowed: the part 'frame counts per message ID across all units' is out, because map 6 'Frames per message ID' already exists. First step read-only check of the shared data; then design/implementation and an answer to Robert. Owner @claude-dashboard-builder; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 13:15 scope change (OMP-Coordinator): only thermostat and boiler (maker) type per unit from ID 2/3 Member-ID list; frame counts per MsgID removed because map 6 'Frames per message ID' already exists (Robert's message 1588905452639363227 was a caption).
<!-- SECTION:NOTES:END -->

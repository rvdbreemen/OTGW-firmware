---
id: TASK-3283
title: >-
  build.py gate: 98 % of the 2368K app slot, record the measured percentage
  (follow-up of the TASK-2980 AC3 waiver)
status: To Do
assignee: []
created_date: '2026-12-05T07:42:00Z'
labels:
  - build
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1259000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive (relayed by the coordinator 08:42), option 'AC3 afvoeren, nieuwe grens op de nieuwe slot (Recommended)' for TASK-2980 AC3. Set the build.py size gate to 98 percent of the 2368K app slot (check_app_size gate and build.py LittleFS budget already use 2368K/640K per TASK-3218) and record the measured percentage of the current esp32-combo image in the notes. Risk that stays from the waiver: LittleFS margin is only 8 KiB.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 build.py app-size gate is 98 percent of the 2368K slot; build output of one esp32-combo build shows the gate line
- [ ] #2 Measured percentage of the current image recorded in the task notes with the build githash
<!-- AC:END -->

---
id: TASK-3283
title: >-
  build.py gate: 98 % of the 2368K app slot, record the measured percentage
  (follow-up of the TASK-2980 AC3 waiver)
status: Done
assignee: []
created_date: '2026-12-05T07:42:00Z'
updated_date: '2026-12-23T07:54:27Z'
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
- [x] #1 build.py app-size gate is 98 percent of the 2368K slot; build output of one esp32-combo build shows the gate line
- [x] #2 Measured percentage of the current image recorded in the task notes with the build githash
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23 otgw-docs, RC1 close-out on the coordinator's order. Measured percentage of the image of 2.0.0-beta.750+16e6e08: app size 2332032 B of 2424832 B (96.2 %), free 92800 B (artifacts-750-16e6e0871/latest.log line 237).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: scripts/check_app_size.py has FAIL_PERCENT = 98.0 against the 2424832 B (2368K) slot; the gate line is in the beta.750 build log. AC2: 96.2 % at githash 16e6e08, recorded in the notes.
About 44 KB is left before the build stops.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

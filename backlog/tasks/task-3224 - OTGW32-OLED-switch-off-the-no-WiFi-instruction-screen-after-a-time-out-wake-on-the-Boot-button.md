---
id: TASK-3224
title: >-
  OTGW32 OLED: switch off the no-WiFi instruction screen after a time-out, wake
  on the Boot button
status: To Do
assignee: []
created_date: '2026-12-03T16:16:00Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1228000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tjfs, 30 Nov 17:12: the OTGW32 OLED keeps showing the no-WiFi instruction screen for ever. Proposal: switch it off after a time-out (default 10 min) and wake it with the Boot button. Approved by Robert (DM 16:13, answer A). Small change, firmware work after beta.522 (frozen today).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Screen goes off after the time-out while Wi-Fi is absent (default 10 min), shown on the OTGW32 bench unit .76 with a capture or photo
- [ ] #2 Boot button wakes the screen again; screen state before, after time-out and after wake is evidenced
- [ ] #3 The Wi-Fi config portal stays reachable while the screen is off (checked on the bench unit)
- [ ] #4 Host test or bench evidence red on the old code and green on the fix; evaluate.py --quick shows no new FAIL
<!-- AC:END -->

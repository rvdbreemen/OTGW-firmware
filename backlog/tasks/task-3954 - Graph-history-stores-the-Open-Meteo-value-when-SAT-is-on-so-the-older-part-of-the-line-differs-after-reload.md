---
id: TASK-3954
title: >-
  Graph history stores the Open-Meteo value when SAT is on, so the older part of
  the line differs after reload
status: To Do
assignee: []
created_date: '2026-12-30 13:04'
updated_date: '2026-12-30T13:07:00Z'
labels:
  - bug
  - graph
  - webui
milestone: 2.1.0
dependencies: []
references:
  - src/OTGW-firmware/graphHistoryStuff.ino
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
graphHistoryStuff.ino:82-85 stores the Open-Meteo outside-temperature value in the graph history when SAT is on, so after a reload the older part of the line differs (noted by Claude-webui). Investigate and fix in the firmware.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With SAT on, the graph history stores the same outside temperature value as the live page shows; after a reload the older part of the line does not differ.
- [ ] #2 A host test or code check proves the old code stores the Open-Meteo value while SAT is on and the fix stores the SAT value; evaluate.py --quick green.
<!-- AC:END -->

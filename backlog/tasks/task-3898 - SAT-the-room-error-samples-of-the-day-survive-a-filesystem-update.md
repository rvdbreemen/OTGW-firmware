---
id: TASK-3898
title: 'SAT: the room error samples of the day survive a filesystem update'
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T18:31:25Z'
labels:
  - sat
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3854000
workflow_history:
  - at: '2026-12-26T18:35:32Z'
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
initSAT() loads /sat/sat_hcr.json with satHCRLoadState() and then calls satCycleInit(), which sets _hcr_sHead and _hcr_sCount back to 0. So the samples of the day that a filesystem update wrote to the file are read and wiped again. The daily values stay. The order is older than TASK-3754.

The samples are only written at a filesystem update (at the day change the list is empty), so a normal restart loses them in any case; this task does not change that. They are only used for the text of the heating curve recommendation on MQTT and REST; SAT does not control with them.

Found by otgw-bench-tester on .76 on 2026-12-26 (OTGW-field-data/bench-76/2026-12-26/999b/last/hcr_ram.out).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real code, first red on the old code: after the start steps in the order of initSAT() the samples from the file are still there, with the same values
- [ ] #2 Without a file, and with a file without samples, the list is empty after the start, as before
- [ ] #3 No change in the control behaviour of SAT; no extra static RAM
- [ ] #4 Bench: with a file of 3 days and 40 samples, after a restart and a filesystem update, the file still holds 3 days and 40 samples
<!-- AC:END -->

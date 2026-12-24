---
id: TASK-3815
title: hd_pace_ovr_no counts on after its sweep has ended
status: To Do
assignee: []
created_date: '2026-12-24T10:11:27Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
references:
  - src/OTGW-firmware/MQTTstuff.ino
priority: low
ordinal: 3771000
workflow_history:
  - at: '2026-12-24T10:11:28Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
the counter hd_pace_ovr_no in device/info reads too high. staleOverrideClearTick() asks the pacer first (src/OTGW-firmware/MQTTstuff.ino:2038 at d3835bb90) and only then checks if there is work left (:2039). Nothing extra is sent and the heating does not notice it. Read in the code, by otgw-dev-2. Robert, interactive in the coordinator session between 10:49 and 10:50 on 2026-12-24: "Ja, in 2.1.0, laag (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test on the real code shows that the counter stands still once the sweep has no work left; red on the old code, green on the change.
- [ ] #2 While there is work left, the counter and the messages sent are the same as before; shown by the same test.
- [ ] #3 python evaluate.py --quick shows no new FAIL.
<!-- AC:END -->

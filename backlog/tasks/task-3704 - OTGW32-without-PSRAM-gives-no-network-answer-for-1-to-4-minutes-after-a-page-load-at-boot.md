---
id: TASK-3704
title: >-
  OTGW32 without PSRAM gives no network answer for 1 to 4 minutes after a page
  load at boot
status: To Do
assignee: []
created_date: '2026-12-22T09:01:58Z'
updated_date: '2026-12-22T11:24:23Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3680000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench unit .76, beta.723, 2026-12-22. After heavy page load in the first minute the unit answers nothing, not even ping, for 1 to 4 minutes. The main loop keeps running (longest loop gap 590 ms), no crash, no restart. The long outages end when the access point drops the unit with reason 16 (GROUP_KEY_UPDATE_TIMEOUT); it joins again within 2 s and works.

The MQTT gate patch is not the cause: 723 does not contain it. The MQTT task does not claim to fix this.

Facts from the key T run (bench-76/gate726/K723_*): 2 boots, both silent for 70 s or more, ping unanswered in both. Only b2 has the heap per second: during the part that was kept, free heap was at least 24288 B and the largest block at least 7664 B; in the last 60 silent seconds free heap was at least 32880 B. By the limits fixed before the run this is HEALTHY: the outage goes on with enough memory, and the fault is below TCP.

Limits of this evidence: judged on one boot (n=1). The first 39 s of the silence are missing, so low memory as the trigger at the start is not excluded; the lowest free heap of those boots was 1712 and 1156 B. Key T came about 35 s after the return instead of within 10 s.

Earlier boots and the full reasoning: OTGW-field-data/_comms/task-3200-gate/draft-task-outage-723.md.

Open questions:
1. Does this reopen the link with TASK-3628 (Ethernet hang)? It was refuted on the heap values, but here the unit is silent with 24 kB or more free. The same cause is not shown either.
2. What was the WiFi and lwIP state during the silence? The heartbeat planned for TASK-3628 AC2 would show it here too, so one diagnostic build can serve both.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A capture names the layer that stops: WiFi driver, tcpip task or memory shortage, with the state per second from the start of the silence
- [ ] #2 The outage is reproduced with a fixed load script, and a control series without page load is reported next to it
- [ ] #3 After the fix the same load gives no silence of 10 s or longer in at least 5 boots; the old build shows it in the same series
- [ ] #4 The notes say whether TASK-3628 has the same cause, with the evidence
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Idea, not for B2 (otgw-dev-2, 2026-12-22): restEffectiveInflightCap() (restAPI.ino) always admits one REST request when none runs, whatever the free heap is (ADR-300). It could answer 503 when the heap is short and a file is being sent. The gain is not measured. In S731_b2 (beta.731, unit .76, lowest free heap 1160 B) the lowest loop sample showed 3204 B free, 1 REST request, 9 TCP connections and 0 files, so this rule might not have helped there. A change needs a decision on ADR-300. Source: OTGW-field-data/bench-76/gate726/S731_b2_devinfo.json.
<!-- SECTION:NOTES:END -->

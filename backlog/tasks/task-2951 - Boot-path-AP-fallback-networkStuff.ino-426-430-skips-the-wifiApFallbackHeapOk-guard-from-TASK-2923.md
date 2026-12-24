---
id: TASK-2951
title: >-
  Boot-path AP fallback (networkStuff.ino:426-430) skips the
  wifiApFallbackHeapOk() guard from TASK-2923
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-11-20T11:53:00Z'
updated_date: '2026-12-24T09:10:48Z'
field_updated_at:
  status: '2026-12-24T09:10:48.324Z'
  assignee: '2026-12-24T08:21:53.866Z'
  content: '2026-12-24T09:10:48.324Z'
labels:
  - firmware
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1079000
workflow_history:
  - at: '2026-12-24T08:21:52Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-24T08:21:53Z'
    from: To Do
    status: In Review
  - at: '2026-12-24T09:10:48Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by otgw-docs (95) during TASK-2950, 2026-11-20. The starved-heap skip of the AP fallback (TASK-2923, after the ieee80211_hostap_attach crash on a starved heap) runs only in the runtime path: wifiNextStateAfterFailedAttempt() at networkStuff.ino:658 calls wifiApFallbackHeapOk(). The boot path ('WiFi: unavailable at boot, skipping config portal -> AP fallback', networkStuff.ino:426-430) calls startAPFallback() directly without that guard. Risk estimate: small, not measured (the heap is usually healthy at boot). Docs (manual 6.1.3 EN/NL, stable notes) say 'at runtime' until this is fixed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test red on the current boot path with a starved heap (startAPFallback reached), green after the guard
- [x] #2 With a normal heap the AP fallback still starts when WiFi is unreachable at boot, after two failed attempts.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24: AC2 has a new text. Robert, interactive in the otgw-docs session, answer read 09:11 on 2026-12-24: "Ja, tekst volgen (Recommended)".

AC1: repaired by 97dccbaa1 (20 December, TASK-3618), which removed the direct call at boot. Red run on the code before it (6a9396445), 01:54 on 24 December: boot starts the access point without a heap check, in both build variants. Green on the code of today. Evidence: OTGW-field-data/_comms/evidence-20261224/2951_old.log and probe2951.py.

AC2: tests/test_ap_fallback_starved_heap 8 of 8 and the 40 boot tests green, 2026-12-24. Host tests only, not shown on a unit.

Old text of AC2: Boot with a normal heap unchanged (AP fallback still starts when WiFi is unreachable at boot)
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
At a start without WiFi the gateway no longer opens its own access point when memory is too low for it. The repair came with TASK-3618 (97dccbaa1), first public in 2.0.0-beta.694.

AC1: host test, red on the code before the repair (6a9396445, boot starts the access point without a heap check, both build variants), green on the code of 2026-12-24. Evidence: OTGW-field-data/_comms/evidence-20261224/2951_old.log and probe2951.py.
AC2: tests/test_ap_fallback_starved_heap.py 8 of 8 (run again 2026-12-24) and 40 boot tests green. The text of AC2 follows the behaviour of today, on Robert's answer read 09:11 on 2026-12-24: "Ja, tekst volgen (Recommended)".

Not verified: host tests only, not shown on a unit. No waiver. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

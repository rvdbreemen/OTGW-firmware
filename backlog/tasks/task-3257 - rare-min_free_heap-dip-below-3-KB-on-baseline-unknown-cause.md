---
id: TASK-3257
title: rare min_free_heap dip below 3 KB on baseline, unknown cause
status: To Do
assignee: []
created_date: '2026-12-04T16:53:00Z'
labels:
  - heap
  - bench
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1246000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Side finding of the TASK-3129 A/B (bench-tester, .76, 2026-12-04): a min_free_heap of 1852 B on the BASELINE build b75b7225d (beta.537, without the static echo change), not visible in the 1 Hz tcpring. The earlier 2120 B dip is therefore not caused by the key press alone. Cause unknown. Next step: read the hd_dip_* snapshot (deepest free-heap dip) of that boot and the telnet/tcpring lines around it; no fix proposed before a cause is found. Ledger: OTGW-field-data/_builds/2.0.0-beta.539.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Cause of the baseline min_free_heap 1852 B dip identified from hd_dip_* and the 1 Hz ring, or shown not reproducible in n boots
<!-- AC:END -->

---
id: TASK-3989
title: >-
  Frost guard: the CH=1 of the guard stays after it ends when a user CS= below 8
  comes back (ADR-379 is silent; Sergeant D/ADR)
status: Done
assignee: []
created_date: '2026-12-31 00:02'
updated_date: '2026-12-31T00:05:00Z'
labels:
  - sat
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3772 (found by otgw-architect in the second reading; noted as known limit without a follow-up task). After the frost guard ends, a user CS= below 8 comes back, but the CH=1 of the guard stays. ADR-379 says nothing about CH after the guard. Needs Sergeant D and an ADR change if Robert takes it up.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Not implemented: decision pending (needs-maintainer-ok); Sergeant D + ADR first if taken up.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 00:04 CLOSED as obsolete / not a bug: ADR-379 already names the CH=1 after the frost guard explicitly as a known drawback (Consequences/Negative: 'The guard does not put a user's CH=0 back when it stops. That is so today as well.'), accepted by Robert on 2026-12-23. No follow-up task. If Robert wants different behaviour, that is a change of ADR-379.
<!-- SECTION:NOTES:END -->

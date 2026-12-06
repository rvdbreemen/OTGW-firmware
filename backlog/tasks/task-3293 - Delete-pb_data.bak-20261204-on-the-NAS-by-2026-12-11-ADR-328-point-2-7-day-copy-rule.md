---
id: TASK-3293
title: >-
  Delete the pb_data copy of 2026-12-06 on the NAS by 2026-12-13 (ADR-328 point
  2, 7-day copy rule)
status: To Do
assignee: []
created_date: '2026-12-06T18:49:00Z'
updated_date: '2026-12-06T19:33:00Z'
labels:
  - remote-telemetry
  - privacy
  - nas
milestone: 2.0.0
dependencies: []
ordinal: 1268000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-328 point 2: Robert chose 2026-12-06 (interactive, before 19:41) '7 dagen (Recommended)': a full pb_data copy with telemetry is deleted within 7 days of making it. pb_data.bak-20261204 was made 2026-12-04 (OTGW-dashboard docs/HANDOFF.md:282, kept 'until the coordinator says' at :294), so its deadline is 2026-12-11. INFER, not checked on the NAS: it already holds records older than 30 days and data deleted on request after 2026-12-04. Robert's choice of the number is recorded; the ADR itself is still Proposed. NAS write: coordinator decides who does it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 ls of /volume1/docker/otgw-recorder quoted before and after: the pb_data copy made by the 2026-12-06 deploy is gone, by 2026-12-13
- [ ] #2 Any other pb_data copy holding telemetry listed with its date and deleted within 7 days of that date
- [ ] #3 Removal recorded in the deploy notes (HANDOFF) with the date
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 20:3x correction (coordinator 20:32): the builder read the NAS at 20:31 (read-only): pb_data.bak-20261204 and _deploy_backup* do not exist, only pb_data (160 MB). The old title and ACs named that copy on the coordinator's and otgw-architect's wrong assumption (the HANDOFF runbook said to make it; nobody had checked that it existed). Retargeted to the pb_data copy made by today's deploy (Robert said yes after 20:29), deadline 2026-12-13. The description's INFER about the 20261204 copy no longer applies. Agent: Claude (otgw-architect)
<!-- SECTION:NOTES:END -->

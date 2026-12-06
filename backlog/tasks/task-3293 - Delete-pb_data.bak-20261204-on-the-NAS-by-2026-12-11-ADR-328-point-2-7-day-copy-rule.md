---
id: TASK-3293
title: >-
  Delete pb_data.bak-20261204 on the NAS by 2026-12-11 (ADR-328 point 2, 7-day
  copy rule)
status: To Do
assignee: []
created_date: '2026-12-06T18:49:00Z'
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
- [ ] #1 ls of /volume1/docker/otgw-recorder quoted before and after: pb_data.bak-20261204 gone, by 2026-12-11
- [ ] #2 Any other pb_data copy or _deploy_backup folder holding telemetry listed with its date and deleted within 7 days of that date
- [ ] #3 Removal recorded in the deploy notes (HANDOFF) with the date
<!-- AC:END -->

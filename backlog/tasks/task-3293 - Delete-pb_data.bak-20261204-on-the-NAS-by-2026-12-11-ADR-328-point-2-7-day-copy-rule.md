---
id: TASK-3293
title: >-
  Delete the pb_data copy of 2026-12-06 on the NAS by 2026-12-13 (ADR-328 point
  2, 7-day copy rule)
status: To Do
assignee: []
created_date: '2026-12-06T18:49:00Z'
updated_date: '2026-12-24T01:23:59Z'
field_updated_at:
  content: '2026-12-24T01:23:59.890Z'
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
- [ ] #4 The btrfs snapshots of volume_1 and the archives not yet scanned (5 dashboard-src-before.tgz, 5 image tars, 2 old source tarballs) are checked for telemetry rows, or listed here as not checked
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 20:3x correction (coordinator 20:32): the builder read the NAS at 20:31 (read-only): pb_data.bak-20261204 and _deploy_backup* do not exist, only pb_data (160 MB). The old title and ACs named that copy on the coordinator's and otgw-architect's wrong assumption (the HANDOFF runbook said to make it; nobody had checked that it existed). Retargeted to the pb_data copy made by today's deploy (Robert said yes after 20:29), deadline 2026-12-13. The description's INFER about the 20261204 copy no longer applies. Agent: Claude (otgw-architect)

2026-12-11 otgw-docs, coverage report of ADR-328 (Accepted) by dashboard-builder, read-only, relayed by the coordinator; the file and line citations are his, not re-opened by otgw-docs. Result: points 1 and 4 are not implemented. POINT 2 (this task), copies: pb_data/backups is empty and no pb_data copy was found in the recorder folder; no Hyper Backup task exists. NOT checked: btrfs snapshots of volume_1. The tarballs and backup folders found hold code and deploy files only (0 real-id hits in the scanned parts); not scanned: 5 dashboard-src-before.tgz, 5 image tars and 2 old source tarballs. otgw-docs did not read the NAS and ticks nothing; AC1 (ls quoted before and after) still needs its quote. The title says by 2026-12-13, the coordinator's order named 2026-12-11; either way the check is due now.

2026-12-11 otgw-docs, on the coordinator's order, no more than this: the dates in this task are not Robert's. Robert's own words are the choice of the rule, '7 dagen (Recommended)' (interactive, 2026-12-06, see the description). The title date 2026-12-13 and the description date 2026-12-11 are each computed from that rule (copy date plus 7 days) and the two differ because they start from different copies (title: the copy of 2026-12-06; description: the copy of 2026-12-04, source OTGW-dashboard docs/HANDOFF.md:282). Both are estimates, not Robert. The title is not changed.

2026-12-11 otgw-docs, relayed from dashboard-builder via the coordinator (not checked by otgw-docs): snapshot facts for the NAS volume. The NAS package list (51 packages) has no Snapshot Replication; Hyper Backup has 0 tasks. Cloud Sync, Syncthing and an Active Backup for Business share exist but are not readable through the connector: NOT CHECKED, Robert looks in DSM: Cloud Sync tasks, Syncthing folders, Active Backup for Business (a look of about 5 minutes, his). So whether a copy of pb_data.bak-20261204 or of the data exists elsewhere is not known. Nothing ticked.

2026-12-24, from dashboard-builder, read-only listing of the recorder folder on the NAS, 01:36, nothing changed: _pb_data_C_20261222 (5.00 GB, 2026-12-22 09:40), pb_data.bak-20261212c (1.79 GB, 2026-12-12 23:00) and pb_data.try-20261212c (1.79 GB, 2026-12-12 23:00). No copies of 4 or 6 December in this folder. The two of 12 December are past the 7 days; they stay until a database check succeeds, and the attempt of 23 December gave no verdict. The copy of 22 December is due on 29 December at the latest. AC2 is not met. Not searched: the rest of the NAS, snapshots and backups elsewhere.
<!-- SECTION:NOTES:END -->

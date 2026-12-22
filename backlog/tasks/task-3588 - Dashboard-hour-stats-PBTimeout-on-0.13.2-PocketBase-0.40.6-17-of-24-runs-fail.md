---
id: TASK-3588
title: >-
  Dashboard: hour-stats PBTimeout on 0.13.2 / PocketBase 0.40.6 (17 of 24 runs
  fail)
status: To Do
assignee: []
created_date: '2026-12-19T12:20:00Z'
updated_date: '2026-12-22T12:07:33Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.1.0
dependencies: []
priority: high
ordinal: 3588000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Owner: dashboard-builder (OTGW-dashboard repo). Raised by the coordinator on 2026-12-19 after a read-only look at the live collection point (Tailscale, no write, no restart).

**Measured (2026-12-19 12:59 to 13:05 local):**
- `/api/jobs`, last 24 h: 24 runs, 7 ok, 17 failed `PBTimeout: timed out`; fail_streak 1, last good aggregate 10:27Z (5531 s old at read time), `/api/overview` `stale true`. Ok runs took 444 s and 931 s. Traceback: `jobs.py` `_build` > `_pass1_unit` > `_recount` > `_hour_stats` (client timeout 30 s, a timed-out read is never asked again, one timeout aborts the run). Slowest read 30.0 s on `/api/otgw-dash/hour-stats`; hot passes 2879 ok, 0 failed.
- Dashboard log since the 2026-12-16 20:04 recreate (older container logs are gone): 29 `PBTimeout` tracebacks, 16th: 1, 17th: 5, 18th: 13, 19th: 10 until 13:00. The 16 Dec 20:27 slot run was ok in 68 s (2906 batches). Before 16 Dec 20:04 the history is NOT available, so the start of the failures and any link to the 14 Dec PocketBase start or the 16 Dec deploy is NOT established.
- Same unit, same 24 h window (3984 batches, 4.0 MB) through the dashboard's own client: 55.2 s first read, 0.4 s second read. One 1 h window with 286 batches: 7.6 s cold. A 1 h window without batches: 0.0 s. So the time depends on cache state, not on a fixed record count.
- NAS: iowait about 34 % over 5 s (CPU user+sys about 6 %, idle about 60 %), rotational HDD RAID5 shared with other apps (Sonarr, influxdb, others), load1 2.9 to 4.4, MemAvailable 4.2 GB, swap in use about 1.4 GB, kswapd active. PocketBase container 6.6 % CPU, 855 MiB. Page cache 4.2 GB against `data.db` 3.09 GB plus `auxiliary.db` 0.84 GB.
- Query: `GET /api/otgw-dash/hour-stats` (otgw_dash_routes.pb.js:11-39): GROUP BY stream/hour/run over `batches` WHERE device AND created range, with `SUM(LENGTH(b.payload))`; index `idx_batches_device_created` exists. Pass 1 calls it per unit for the forward hours and for ONE 24 h reconciliation window per unit per run.

**Hypothesis, UNPROVEN:** the failing step is IO-bound cold reads of the payload pages that `SUM(LENGTH(payload))` has to touch; they are no longer in the page cache and the disks also serve other apps. Not verified: the payload column type (LENGTH of TEXT reads the value, LENGTH of BLOB should not; the batches schema is not in the dashboard repo), per-process IO, other scheduled IO at those hours.

**Fix A (prepared locally, NOT deployed, NOT pushed): dashboard image 0.13.3, commit 3210593 in the OTGW-dashboard repo:** hour-stats read timeout 120 s, reconciliation window 6 h instead of 24 h (30 days in 120 runs instead of 30), counter `pb_reads.reads_30s_or_more` in `/api/jobs`; a timed-out read is still never asked again (no retry storm, KennisBank lesson about the 900 s query retried twice). Evidence: dashboard repo `docs/EVIDENCE-0.13.3.md`. Deploy only on Robert's per-action yes.

**Fix B (proposal, later window):** do not compute `SUM(LENGTH(payload))` at read time (store the length at insert, or another way to count bytes). Needs the payload column type read from the PocketBase schema FIRST; it is a hook or migration change (restarts PocketBase, a window, ADR-302 applies to any copy).

**Fix C (Robert's box, not this task):** less competing IO on the HDD RAID5, more page cache.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red then green: a test that fails on 0.13.2 and passes on 0.13.3 for each part of fix A (read timeout 120 s, 6 h reconciliation window, 30 s counter), plus a guard test that a timed-out read is not asked again; mutants for each are RED
- [ ] #2 After Robert's per-action yes and a deploy of 0.13.3: `/api/jobs` over at least 24 h shows the number of failed runs and `pb_reads.reads_30s_or_more` next to the 17 of 24 failed runs of 2026-12-19; the numbers are reported with the command and the read time
- [ ] #3 Before any fix B: the payload column type is read from the PocketBase schema and written in this task; the decision between fix B and leaving it follows from the numbers of AC2
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->

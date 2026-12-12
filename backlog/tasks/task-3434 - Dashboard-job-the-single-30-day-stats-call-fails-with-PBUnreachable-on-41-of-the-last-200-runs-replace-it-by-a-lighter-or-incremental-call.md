---
id: TASK-3434
title: >-
  Dashboard job: the single 30-day stats call fails with PBUnreachable on 41 %
  of the last 200 runs, replace it by a lighter or incremental call
status: To Do
assignee: []
created_date: '2026-12-12T12:04:25Z'
labels:
  - dashboard
  - remote-telemetry
milestone: m-2
dependencies: []
priority: medium
ordinal: 1367000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The dashboard job run fails on its 30-day stats call: GET /api/otgw-dash/stats?since=... (Jobs._build in app/dashboard/jobs.py, one SQL pass over 30 days, client timeout 900 s) ends with PBUnreachable: Remote end closed connection without response. Server numbers only, no unit ids, times UTC, read-only from /api/jobs and dash_job_runs on the NAS, 2026-12-12.

Facts: /api/jobs summary_24h at 11:57Z: 47 runs, 29 ok, 18 failed, 0 unfinished, duration avg 908 s, max 2058 s. The last 200 run records (2026-12-10 02:50Z to 2026-12-12 10:57Z, before the one-run-an-hour schedule of dashboard 0.9.8, so up to 4 runs an hour): 118 ok, 82 failed (41 %); failed per day 42 of 98, 30 of 84, 10 of 18 (12-12 until 10:57Z); failed runs median 504 s, max 2720 s; ok runs median 230 s, max 2057 s; 48 of the 82 failures start between 00:00Z and 06:59Z. The start run after the 0.9.8 recreate began 11:19:42Z and failed at 11:56:51Z (37 min) with the same error; PocketBase logged no panic and was not restarted. After the ADR-328 hook step (10:16-10:22Z) the runs 10:27Z (1117 s), 10:57Z (732 s) and 11:12Z (285 s) were ok: too few runs to say the hook step changed anything.

Hypothesis, NOT verified: the single 30-day pass holds one PocketBase read connection for minutes; together with the other load (device batches, the hot pass every 75 s, the retention cron at :37, NAS IO) PocketBase or the Docker bridge drops the connection. The first run after a recreate rebuilds all 30 days and is the heaviest. A retry rule does not help: it repeats the same heavy call. Related: TASK-3354 (same error, measurement windows), TASK-3361 (client lock).

Direction, per the coordinator 2026-12-12: a lighter or incremental stats call (only the days not yet in dash_aggregates, or paged by day or unit with a shorter timeout per page), not a retry rule. Not covered: no live measurement of the SQL time, no PocketBase-side reason for the closed socket, the night/day split is from start hours only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The time, rows and bytes of the 30-day stats call are measured on the synthetic PocketBase with 30 synthetic days for 10 units, and the numbers are in the task notes, before any code change
- [ ] #2 A lighter or incremental stats call (only days not yet aggregated, or paged by day or unit) replaces the single 30-day pass, with a test that is red on the old call and green on the new one
- [ ] #3 The first run after a container recreate no longer reads all 30 days in one call: the longest single PocketBase read of a run is measured before and after on the synthetic PocketBase
- [ ] #4 The failure rate of job runs over 24 h on the NAS is read-only compared before (41 percent of the last 200 runs, 18 of 47 in 24 h) and after, with the NAS load of both periods stated
- [ ] #5 What was not verified is listed in the final summary, with the cause of the closed socket named as verified or still a hypothesis
<!-- AC:END -->

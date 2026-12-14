---
id: TASK-3439
title: >-
  Dashboard job: process in small steps once an hour (skip when busy), replace
  the 30-day stats query by small per-unit indexed queries
status: Done
assignee: []
created_date: '2026-12-13T18:40:54Z'
updated_date: '2026-12-14 21:56'
labels:
  - dashboard
  - remote-telemetry
dependencies: []
priority: high
ordinal: 1368000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The dashboard job (app/dashboard/jobs.py, dashboard repo) has done no processing for about 23 h. Read-only measurements 2026-12-13 19:2x-19:3x local, no unit ids: /api/jobs summary_24h 17 runs, 1 ok, 16 failed, every failure "PBUnreachable: timed out" with batches_decoded 0; seven of the ten newest failed runs lasted exactly 2720 s = 900 + 5 + 900 + 15 + 900 (the 30-day /api/otgw-dash/stats call hits its 900 s timeout and the TASK-3354 read retry PB_READ_RETRY_WAITS=5,15 sends it twice more). batches 748,700 rows, 12 devices. The hot pass (small paged per-unit reads) went 16 of 16 in the same period. The 0.9.9 start run (container 18:07Z, narrow 4-day window) passed the stats call without a retry and was decoding the backlog at 100 % CPU.

Causes, ranked (full analysis: dashboard repo docs/ANALYSIS-job-processing-2026-12-13.md): (1) one large pass-1 query over 30 days, with SUM(LENGTH(payload)) that most likely reads every payload; (2) a timeout is retried as if PocketBase were down; (3) all or nothing per run: a pass-1 failure throws away the decode work of pass 2, so the backlog grows; (4) pass 2 and the hot pass page by OFFSET, with a device.uid join filter; (5) one write transaction per run of up to 20,000 ops (record-by-record deletes) holds the single SQLite writer; (6) scheduling has many paths (idle floor, retry after failure, start loop, forced runs); (7) a failing job raises no signal.

NOT verified: why the 30-day query takes more than 15 minutes (no EXPLAIN QUERY PLAN run); whether PocketBase keeps executing a query after the client hangs up (stacked retries); how long commits hold the write lock.

Decisions by Robert, 2026-12-13: many small queries PocketBase answers quickly instead of large ones; the processing starts once an hour, and a slot whose run is still going is skipped (rather leave room now and then); one run attempt at container start (also skipped when a run is going, no start loop, no retry); request_run triggers (delete-all, deregister, state change, a read with no aggregate) never start a run outside the slot, they wait for the next one (accepted: an aggregate can be missing or stale for up to an hour).

Related: TASK-3434 (the stats call, its 0.9.9 stopgap), TASK-3354 (read retry), TASK-3361 (client lock). Base the code on dashboard lane/job-schedule (0.9.9, e9b5d3d), not master. No deploy without the coordinator go.
<!-- SECTION:DESCRIPTION:END -->

## Implementation and evidence (2026-12-13, lane `lane/task-3439` on top of dashboard `lane/job-schedule` e9b5d3d)

Code written and tested on the laptop with real PocketBase 0.40.6; **not committed to the firmware tree, not deployed, not released**. Details and the measured/not-verified split: dashboard repo `docs/HANDOFF.md` section 42; decision: `docs/adr/ADR-002-process-the-dashboard-hourly-in-small-committed-steps-and-replace-the-30-day-statistics-query.md` (Accepted, Robert 2026-12-13).

- pbclient: `PBTimeout`; a timed-out read is not retried, a refused/reset connection still is (`test_pbclient_retry`).
- Scheduler: one slot an hour, `skipped` counter, no retry after a failure, no idle floor, one start attempt, `request_run` marks work for the next slot only (`test_job_schedule`, `test_jobs_startup`, `test_jobs_wakeup`).
- Deadline: 40 min (`JOB_RUN_DEADLINE_MIN`); pass 1 and pass 2 stop and store their watermarks (`test_hour_stats`).
- Keyset + per-unit commits in pass 2 and the hot pass (mutants `job-counts-a-batch-twice`, `hot-pass-pages-with-a-moving-watermark`).
- ADR-002 accepted before the pass-1 code; the 30-day `/stats` route is removed and `GET /api/otgw-dash/hour-stats` returns the same figures for one device and at most 24 h; `st1:<uid>` holds the forward watermark, the delete-day audit cursor and the reconciliation cursor (one older day per run). Equivalence with the exact old SQL, delete-day, delete-all and deregister: `test_hour_stats_pb`.
- Capped commits (300 ops) and chunked purge (500 records per step) (`run_mutants.py`: `purge-never-deletes`).
- `job.degraded` in `/api/jobs` and `job_degraded`/`job_fail_streak` in `/healthz`, a signal only (`test_job_signal`).
- Full suite on the lane: `Ran 487 tests ... OK`, 0 skipped (PocketBase 0.40.6, frontend tests included).
- **Live since 2026-12-13 20:40Z as 0.10.0** (image `31b8f31` + new `routes` hook, one recreate; tag `v0.10.0` on `31b8f31`). Its start run hit PocketBase's rate limit (429): the first run under ADR-002 started pass 1 at the 30-day horizon and sent ~30 calls per unit in a burst. **0.10.1** (image `8f4143e`, image-only, tag `v0.10.1`) fixes it: a first run with stored rows starts at the newest stored hour, calls are spaced (`JOB_PB_INTERVAL_S`, 0.35 s), and a 429 is retried (2 s/4 s; a timeout still never is). The DS918+ has no CFS, so `cpus: 1.0` was removed from the compose fragment.
- **Verified live:** `/api/version` 0.10.1/8f4143e; `/healthz` ok, `job_degraded false`; `/api/jobs` has `run_deadline_s`, `skipped`, `job`; old `/stats` 404 and a live `hour-stats` probe returned 2 rows in 23 ms. The 0.10.1 start run: ok in 43 s, 2206 batches. **The scheduled run of 22:27Z: ok in 115 s, 7007 batches decoded**. Every recorded run since the 0.10.1 fix is ok; the 0.10.0 start run at 20:40 failed with 429 and left no row. Master is on 0.10.1 (`040da72`, plus verification-docs commits).
- **AC10 measured and met (2026-12-14 20:48Z, `docs/MEASUREMENT-0.10.1-24h.md`):** the full 24 h 01 m window after the 0.10.1 start: **25/25 runs ok (100%)**, 24/24 hourly slots, **0 skipped**, 0 deadline hits; duration **avg 122.8 s, max 176.5 s, last 153.5 s** (before: last good 2086 s, failures 2191–2821 s); **174,884 batches decoded**; pass-1 `hour-stats` probe 5× **22–35 ms**; 175,456 ingested vs 174,884 decoded (99.7%, indirect); no 429/traceback/timeout/5xx **log lines** in dashboard, PocketBase or cloudflared logs (a log-line count, not an error count); **12 `timed_out_reads`**, none failed a run; 0 `stats:` markers left; hot 1089 passes, 0 failed. The slowest **successful** client read is the aggregate page read (30.9 s), not a job call. **Not verified: upload errors per request** (the cloudflared log lacks the `batches/records` path/status; 0 upload lines is not a zero-error count), the old 30-day query's exact cause, live browser rendering, and a full 30-day equivalence on live data (synthetic tests only).

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A read that times out is not retried (test red on the current pbclient, then green); a refused or reset connection is still retried
- [x] #2 The job starts only at the hourly slot; a slot whose run is still going is skipped and counted in /api/jobs; no retry after a failure and no idle floor (tests)
- [x] #3 At container start exactly one run attempt, skipped when a run is going; request_run never starts a run outside the slot (tests)
- [x] #4 A run stops at its deadline and the next run continues from the stored watermarks (test)
- [x] #5 Pass 2 and the hot pass read by keyset on device id, never by OFFSET; each unit commits its rows and watermark in its own transaction, so a failure late in a run keeps the earlier units' work (tests)
- [x] #6 An ADR for the incremental pass 1 is accepted before that code is written (ADR-002, Robert 2026-12-13)
- [x] #7 No PocketBase call of the job covers more than one device and 24 h; the 30-day /api/otgw-dash/stats call is no longer used; hourly figures (batches, bytes, gaps, delays) equal the old query on the same data (equivalence tests, delete-day and delete-all cases included)
- [x] #8 Commits are capped (a few hundred ops) and the purge runs in chunks
- [x] #9 /api/jobs and /healthz show a job-degraded signal after repeated failed runs
- [x] #10 Before/after measurement on the NAS (run duration, slowest call, skipped slots, ok share over at least 24 h) recorded with measured vs not verified marked (docs/MEASUREMENT-0.10.1-24h.md: 25/25 ok, 122.8 s avg / 176.5 s max, 0 skipped, pass-1 probe 22–35 ms; 12 `timed_out_reads`, none failed a run; upload errors per request **not verified**); deployed with Robert's go
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Lane from dashboard lane/job-schedule. Each change test-first (red, then green), evidence in the repo evidence file.
2. pbclient: a read that died on a timeout is never retried; only a refused or reset connection is.
3. Scheduler: fixed slot at JOB_MINUTE, skip when the lock is held (counted as skipped in /api/jobs), no make-up run, no retry after failure, no idle floor; one attempt at container start; request_run only marks work for the next slot.
4. Run deadline (about 40 min): every step checks the budget and leaves the rest for the next hour.
5. Pass 2 and the hot pass: keyset reads on device = <id> and (created, id), perPage 200-500, never OFFSET; commit per unit (derived rows and watermark together).
6. ADR: incremental pass 1 (changes the one-transaction-per-run rule of ADR-001, replaces the 0.9.9 stats window and its delete logic).
7. Hook route GET /api/otgw-dash/hour-stats (one device, at most 24 h, same SQL plus b.device = {:d}, index (device, created)); each run recounts the new hours per unit, the (unit, hour) pairs named by dash_audit since the last processed row, and one older day per unit (all 30 days in 30 runs). The 30-day call goes.
8. Purge in chunks and commits capped at a few hundred ops.
9. A job-degraded signal in /api/jobs and /healthz like the hot pass has.
10. Measure before and after: call durations and rows, run duration, skipped slots, upload errors during commits. Hook deploy restarts PocketBase: follow the stop rule.
<!-- SECTION:PLAN:END -->

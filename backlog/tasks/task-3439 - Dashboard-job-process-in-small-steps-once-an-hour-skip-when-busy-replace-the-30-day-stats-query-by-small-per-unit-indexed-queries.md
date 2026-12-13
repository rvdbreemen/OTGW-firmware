---
id: TASK-3439
title: >-
  Dashboard job: process in small steps once an hour (skip when busy), replace
  the 30-day stats query by small per-unit indexed queries
status: To Do
assignee: []
created_date: '2026-12-13T18:40:54Z'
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

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A read that times out is not retried (test red on the current pbclient, then green); a refused or reset connection is still retried
- [ ] #2 The job starts only at the hourly slot; a slot whose run is still going is skipped and counted in /api/jobs; no retry after a failure and no idle floor (tests)
- [ ] #3 At container start exactly one run attempt, skipped when a run is going; request_run never starts a run outside the slot (tests)
- [ ] #4 A run stops at its deadline and the next run continues from the stored watermarks (test)
- [ ] #5 Pass 2 and the hot pass read by keyset on device id, never by OFFSET; each unit commits its rows and watermark in its own transaction, so a failure late in a run keeps the earlier units' work (tests)
- [ ] #6 An ADR for the incremental pass 1 is accepted before that code is written
- [ ] #7 No PocketBase call of the job covers more than one device and 24 h; the 30-day /api/otgw-dash/stats call is no longer used; hourly figures (batches, bytes, gaps, delays) equal the old query on the same data (equivalence tests, delete-day and delete-all cases included)
- [ ] #8 Commits are capped (a few hundred ops) and the purge runs in chunks
- [ ] #9 C:/Program Files/Git/api/jobs and /healthz show a job-degraded signal after repeated failed runs
- [ ] #10 Before/after measurement on the NAS (run duration, slowest call, skipped slots, ok share over at least 24 h) recorded with measured vs not verified marked; deploy only after the coordinator go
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

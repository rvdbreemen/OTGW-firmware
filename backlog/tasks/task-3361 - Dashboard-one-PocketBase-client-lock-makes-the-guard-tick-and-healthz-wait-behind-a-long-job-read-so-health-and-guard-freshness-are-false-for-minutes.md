---
id: TASK-3361
title: >-
  Dashboard: one PocketBase client lock makes the guard tick and /healthz wait
  behind a long job read, so health and guard freshness are false for minutes
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T07:19:35Z'
updated_date: '2026-12-10T11:25:00Z'
labels:
  - remote-telemetry
  - dashboard
dependencies: []
priority: medium
ordinal: 1309000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
One shared PocketBase client lock makes the guard tick and /healthz wait behind a long job read, so /healthz and the guard freshness are false for minutes while PocketBase is fine. Found 2026-12-10 08:12 local at the deploy of dashboard 0.9.0 (image ccc2356).

Evidence (read in code and measured, NAS 2026-12-10):
- app/dashboard/pbclient.py lines 65 to 67: request() holds self._lock for the whole HTTP request; last_ok is set only when a request completes (line 82). Guard.tick (guard.py), the job threads and the hot-store thread share the one PBClient built in main.py lines 16 to 22.
- service.py health(): ok needs the age of the last completed PocketBase request below HEALTH_MAX_AGE_S (300) and the age of guard.last_valid below the same limit.
- New container started 07:12:03Z: /healthz ok false until about 07:16:25Z (4.5 min), pb_read_age_s rising 24 to 228 s, guard_age_s null. Docker health log: exit -1, 1, 1, then 0 (healthy; the failing streak never reached 3). PocketBase answered /api/health in 1 to 130 ms the whole time and a second PBClient (docker exec) read dash_guard in seconds, so PocketBase was not down. The old container shows the same design: its last guard checked_at was 07:09:57Z, 2 min before the recreate, while its job ran 5 to 13 min of every 15.
- Why it matters: the ingest gate (pocketbase/pb_hooks/otgw_dash_lib.js lines 78 to 87), if dash_settings fail_closed_mode is switched to always or only_if_low and dash_guard.armed is true, returns 503 to every unit when checked_at is older than FAILCLOSED_MS (30 min). Two long job reads in a row can keep the guard stale that long. Default mode never is not affected; the key is absent in dash_settings on 2026-12-10, so nothing is refused today.
- Not part of the 0.9.0 deploy. Fix options, not decided: the guard gets its own PBClient (own lock and token); or request() releases the lock during the HTTP call and holds it only for the token renewal; or one client per thread.
- Added 2026-12-10 08:50 local (measured, cause not proven): the same lock very likely also hangs the dashboard's own PocketBase-reading routes during every job run. During the 07:42:00 to 07:46:07Z run (247 s, an incremental run of 1,321 batches) 12 of 12 polls of GET /api/jobs, spread from 07:42:10 to 07:45:30Z with a 15 s client time-out, got no answer (empty reply), while /healthz kept answering (pb_read_age_s 12 s at 07:46:32Z) and the cached overview is served from memory. A poll of /api/jobs during the decode phase of the first catch-up run (07:30:01Z) answered at once, and the polls before 07:42 and after 07:46 answered; so it is the first part of a run (the one SQL read of the stats route, one request holding the lock) that blocks. /api/jobs reads dash_job_runs through the same shared client. Consequence for Robert's panel: for about 3 to 4 minutes of every 15 the "Processing" panel can hang or time out until this is fixed. Not checked: which other routes hang (units, charts, hot store reads); whether the browser or the proxy shows an error or just waits; what the second UI request does in the meantime. Measure first on the NAS with a request loop against each route during one run, before choosing a fix.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red test first: a PBClient request of the job thread blocks longer than the guard interval; Guard.tick still completes and last_valid moves (red on app/dashboard of 0.9.0 ccc2356, green after the fix)
- [x] #2 Service.health() is ok while a long job read is in flight when the guard reading is fresh (test with a slow fake PocketBase; red on 0.9.0)
- [x] #3 Mutant: hold the lock for the whole request again, or give the guard back the shared client; the test of AC 1 goes red; added to tests/run_mutants.py
- [x] #4 Measured on the NAS after the fix: guard_age_s stays below 120 s during one full job run (read /healthz every 30 s), evidence in the task notes
- [x] #5 No behaviour change of the ingest gate: fail_closed_mode stays default never, tests.test_pb_gate unchanged and green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fix 2026-12-10 (dashboard repo, branch lane/task-3361-pbclient from master c819d04; NOT deployed, NOT built into an image): PBClient keeps ONE client, holds its lock only while a login or a token replacement runs (never during the HTTP call), re-logs in once per stale token (compare with the token that was refused), and has its own cap of 4 requests in flight at once for every caller (guard, job, hot store, every route; setting PB_MAX_INFLIGHT). The old whole-request lock was also an accidental cap of one towards PocketBase.
- Red on ccc2356 (git archive + OTGW_APP_DIR): tests.test_pbclient_lock Ran 5, FAILED (failures=3): second caller waited behind a held-open read, Guard.tick waited (last_valid never moves, /healthz false), the dash_job_runs read of /api/jobs waited. Tests 4 and 5 (token handling under threads) are green on old and new code on purpose.
- Cap tests (added after the coordinator's question on the bound): without the cap 11 requests were in flight at once at the fake PocketBase for 12 callers (test red), with the cap at most 4.
- Green: tests.test_pbclient_lock + tests.test_pbclient_token Ran 12 OK; full suite Ran 296 tests in 327.4 s OK (288 before + 8 new), tests.test_pb_gate unchanged and green (AC 5).
- Mutants (9 new, all RED): pbclient-lock-held-for-the-whole-request, -guard-tick-waits, -jobs-route-waits, pbclient-first-login-without-the-lock, pbclient-re-login-for-every-stale-request, pbclient-no-cap, pbclient-cap-of-one, pbclient-cap-of-three, config-cap-default-wrong. The 15 time-*, 2 pass1-* and 19 map-* mutants re-run on the fix: 36 of 36 RED.
- Cap 4 is a choice by reasoning (job + hot-store pass + two raw series reads is the ordinary worst case; the NAS disk is the bottleneck), not measured; PB_MAX_INFLIGHT changes it without a code change.
- DEPLOYED 2026-12-10 (laptop local = UTC + 1): dashboard image 770421a (0.9.1, tarball sha256 dbf896ed2ea1d71f8df9a23044ef0383209d00e896726ed009377da61a782924), dashboard container only (PocketBase and cloudflared untouched, hooks unchanged), recreate 10:17:37Z to 10:17:58Z, no unit data window. Before: dash_guard.armed True, guard_on False, fail_closed_mode key absent (= never), read 10:16:48Z. Rollback kept ready: DASH_TAG=ccc2356 (image stays on the NAS). Dashboard down about 21 s (poller code 000 from 10:17:43 to 10:18:04Z).
- AC 4 measured, poller on the NAS every 5 s (healthz, /api/jobs, /api/stats, /api/overview, curl max-time 30), 196 good ticks 10:17:34 to 10:34:14Z: 0 non-200, 0 health not ok; max answer time healthz 0.090 s, jobs 0.088 s, stats 0.112 s, overview 0.154 s; guard_age_s max 60 (one tick per 60 s, never above 60), pb_read_age_s max 5. Container-start run 10:18:04 to 10:19:12Z (68 s, ok, 252 batches); scheduled run 10:27:00 to 10:30:47Z (228 s, ok, 766 batches, 45 ticks inside it: guard_age_s max 60, all four routes 200, max 0.144 s). Load1 max 6.07 at one tick (10:30:50Z, end of the scheduled run), no three-minute stretch above 6; between the runs up to 5.13 (syncthing and other NAS jobs, not the dashboard).
- Before, same routes on 0.9.0 (ccc2356): /healthz false for 4.5 min after the 0.9.0 recreate; 12 of 12 /api/jobs polls unanswered during the 07:42Z run; 09:47 local with a run in progress /healthz 503 three times in 30 s (pb_read_age_s 309 to 339, guard_age_s 323 to 354) and /api/jobs no answer in 10 s twice then 200 after 7.4 s; 13 consecutive /api/jobs polls unanswered 09:31 to 09:35Z (run 09:27Z, 469 s, failed).
- Run failures: on ccc2356 (07:12Z to 10:12Z) 13 runs, 3 failed, all PBUnreachable "Remote end closed connection without response" (08:42Z, 08:52:49Z, 09:27Z). On 770421a so far 2 runs, 2 ok. AC 4 wording (coordinator 11:35): no regression seen in 2 runs, failure rate not shown fixed or worse, n=2 (with a 23 percent rate two ok runs have a probability of about 59 percent), so this fix is NOT shown to reduce those failures.
- Second scheduled run 11:42:00 to 11:46:11 local (10:42:00 to 10:46:11Z): 251 s, ok, 914 batches; 50 poller ticks inside it, 0 non-200, slowest answer 0.115 s, guard_age_s max 60; load1 up to 6.72 for about 1 min (10:42:29 to 10:43:29Z), never 3 min above 6. Poller totals 340 ticks 10:17:34 to 10:46:17Z, 0 non-200, slowest 0.155 s. So 3 runs on 770421a, all ok (n=3; still no statement on the failure rate).
- Dashboard repo commits (local, lane/task-3361-pbclient, not pushed): 770421a (fix, tests, mutants, VERSION 0.9.1), 3cda6f0 (docs: VERSIONS, HANDOFF section 30), tag v0.9.1 on 770421a. Longest PocketBase request time: not measured. Whether four parallel reads raise the NAS load: not shown either way (one run each; 08:57 local run on 0.9.0 had load1 4.98 to 6.40, the 11:27 run 5.83 at most).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Fixed and live: dashboard 0.9.1 (image 770421a, dashboard repo commit 770421a, tag v0.9.1; docs 3cda6f0), deployed 2026-12-10 11:17 local to the dashboard container only. PBClient no longer holds its lock during the HTTP call (only around a login or a token replacement, one re-login per refused token), and one cap of 4 PocketBase requests in flight (PB_MAX_INFLIGHT) now replaces the accidental cap of one the old lock had. Evidence: red on 0.9.0 (3 of 5 new tests fail), green now, full suite 296 OK, 9 new mutants and the 36 older ones red; on the NAS 340 poller ticks over a start run and two scheduled runs gave 0 non-200 answers, slowest 0.155 s, guard_age_s never above 60 (before: /healthz false 4.5 min after a recreate, /api/jobs unanswered during runs).

NOT shown, so not claimed: (1) the rate of the PBUnreachable run failures: 3 of 13 runs failed on 0.9.0, 0 of 3 on 0.9.1 (n=3, no statement either way; TASK-3354 stays open for the all-or-nothing run); (2) the longest PocketBase request time (the dashboard does not log it); (3) the cap of 4 under real load: the value is a judgement, no run was long enough to hold more than the job read, and load1 peaks of 5.83 and 6.72 cannot be compared with 0.9.0 runs under other NAS load; (4) the first token renewal at 80 percent of the token life (not reached in the watch); (5) the Processing panel in a browser (only the routes were measured).
<!-- SECTION:FINAL_SUMMARY:END -->

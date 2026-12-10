---
id: TASK-3361
title: >-
  Dashboard: one PocketBase client lock makes the guard tick and /healthz wait
  behind a long job read, so health and guard freshness are false for minutes
status: To Do
assignee: []
created_date: '2026-12-10T07:19:35Z'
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
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red test first: a PBClient request of the job thread blocks longer than the guard interval; Guard.tick still completes and last_valid moves (red on app/dashboard of 0.9.0 ccc2356, green after the fix)
- [ ] #2 Service.health() is ok while a long job read is in flight when the guard reading is fresh (test with a slow fake PocketBase; red on 0.9.0)
- [ ] #3 Mutant: hold the lock for the whole request again, or give the guard back the shared client; the test of AC 1 goes red; added to tests/run_mutants.py
- [ ] #4 Measured on the NAS after the fix: guard_age_s stays below 120 s during one full job run (read /healthz every 30 s), evidence in the task notes
- [ ] #5 No behaviour change of the ingest gate: fail_closed_mode stays default never, tests.test_pb_gate unchanged and green
<!-- AC:END -->

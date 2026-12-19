---
id: TASK-3434
title: >-
  Dashboard job: the single 30-day stats call fails with PBUnreachable on 41 %
  of the last 200 runs, replace it by a lighter or incremental call
status: Done
assignee: []
created_date: '2026-12-12T12:04:25Z'
updated_date: '2026-12-17T08:06:46Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-12 14:05 dashboard-builder, step log (coordinator order: option (c) with (b) inside 0.9.9).
STOPGAP, not the fix: dashboard lane/job-schedule, build 3142110 (commits 01a05a0, 3142110). Pass 1 of the job run now asks PocketBase for the last 4 days (from a whole hour, STATS_WINDOW_DAYS, 0 = old) instead of 30 days in one call; the older hours come from the dash_unit_stats rows earlier runs stored (read after the stats call, never written back). A full 30-day pass remains: no stored rows, last good run older than the window, and once a day (stats:full / stats:try markers in dash_settings; never the start run; one attempt per 6 h, the attempt is written before the call).
VERIFIED (laptop, single modules, real PocketBase 0.40.6): tests/test_stats_window.py 24 OK (fake PocketBase, pure plan); tests/test_stats_window_pb.py 11 OK (narrow run = full run on dash_unit_stats rows AND on the whole aggregate incl. statistics page with uneven delays; delete-day inside and outside the window, delete-all, deregister, each followed by a narrow AND a full run: no deleted row or aggregate count comes back; a delete-day / deregister landing during the stats call; a delete-day landing after the rows were read; edge hour of a deleted day; marker across a restart; failed full pass not repeated at once). Red first on f332e9b: 8 of 9 PocketBase tests red (the 9th, failed-full-pass, was too weak and was tightened), 9 FAIL + 8 ERROR of 22 fake-PB tests. 15 mutants in tests/run_mutants.py, all RED. 13 modules that build Jobs (test_app 37, daily_average 8, device_location_read 18, ensure_fresh 4, hot_pass_paging 1, job_schedule 19, jobs_startup 4, jobs_wakeup 2, local_days 17, map_location 30, versioning 6, plus the two new) run one by one on the laptop: all OK. A review found a real retention gap in the first version (stored rows read BEFORE the stats call, so a delete during the call was still counted in that run's aggregate); fixed (rows read after the call), both racing tests red on the old ordering.
NOT VERIFIED: the full non-frontend suite (411 by the loader, runs on the NAS only), any run on live, the size of the effect on the real call (no before/after measurement exists), WHY the 30-day call fails (still open: all three runs after the 0.9.8 recreate failed with the same call, hypothesis "first run after recreate rebuilds 30 days" was wrong). The window only shortens the call.
Bounded effects, documented: the partial hour at the 30-day boundary keeps the value an earlier run stored (at most 1 hour of batches); a batch received in the first hour after a deleted day outside the window can be missing from the derived rows until the next full pass (within a day).
Expectation after deploy: start run narrow; the second run is the first reconciliation (no stats:full marker yet) and is a full 30-day call; if it fails that is by design, narrow runs follow for 6 h.

2026-12-12 14:20 dashboard-builder, step log 2: second reader's findings (coordinator's independent read of f332e9b..3142110), build now d145fd8 (lane/job-schedule, not pushed).
FIXED with tests first (21 of 46 window tests red on 3142110): (1) delete-day removes the whole hour row of every hour that held a deleted batch, so other days' batches of that hour were missing until a full pass: an audit delete-day row after the last full pass now makes the next run (never the start run, 6 h throttle) a full pass. (2) hole trigger ignored the throttle (after days of failures every run would ask for 30 days again): a gap since the last good run now widens the window back to that run's hour; PocketBase test shows widened narrow == full pass on the whole aggregate. (6) malformed stats:* marker raised on every run: now counts as no marker. (7) window 0 is the old code path with no extra read or marker. (8) STATS_WINDOW_DAYS clamped 0..30.
KNOWN, documented as bounded in docs/EVIDENCE-0.9.9-stats-window.md: (3) a delete landing after the in-window rows were read is the same race the old 30-day pass had (next run corrects, inside ADR-302 7 days); (4) boundary hour can overcount < 1 h; (5) list_all offset paging without sort can skip rows while a purge runs (temporary undercount, pre-existing client behaviour); (9) a silent unit's newest row keeps a stale state/fw/board until a full pass.
VERIFIED on the laptop: test_stats_window 34 OK, test_stats_window_pb 12 OK (real PocketBase 0.40.6), 21 stats mutants RED, 11 other Jobs-building modules one by one OK. NOT VERIFIED: full suite (422 by the loader, NAS only), any live run, effect size, why the 30-day call fails (still open).

2026-12-12 14:41 dashboard-builder, step log 3: second independent read of d145fd8, build now 3cfc254 (lane/job-schedule, not pushed).
B1 (real, red on d145fd8 with 5 real-PocketBase tests): a delete-all, delete-day or deregister that lands after the 30-day stats query took its snapshot but before the stored rows are read was written back by the full run and rebuilt by every later narrow run as an older-than-window hour until a full pass succeeded. FIXED: the run re-reads dash_audit for deletes newer than its own start after the stats call and drops those hours from what it writes; every delete after the last full pass asks for a full pass and until one succeeds the narrow runs do not rebuild the hours it took.
B2: a delete right after a full run was held back 6 h by that run's own attempt marker: a delete newer than the last attempt now bypasses the throttle. HONEST CORRECTION: the earlier claim 'up to 6 h' for the delete-day edge hour was wrong: if the full pass keeps failing (the open cause) the edge hour is not restored until one full pass succeeds; the rows a delete took never come back meanwhile.
B3 future/non-finite marker = no marker; B4 STATS_WINDOW_DAYS bad value = default 4, no crash at start.
VERIFIED on the laptop: test_stats_window 40 OK, test_stats_window_pb 17 OK (real PocketBase 0.40.6), 27 stats mutants RED, 11 other Jobs-building modules one by one OK. NOT VERIFIED: full suite (433 by the loader, NAS only), any live run, effect size, why the 30-day call fails (still open).

2026-12-12 15:08 dashboard-builder, step log 4: third and fourth independent reads, build now f2347b8 (lane/job-schedule, not pushed).
Third read (3cfc254): a delete-day only deletes the derived rows of the created hours of the batches it deleted, the audit has the t0 range: narrow runs now drop an hour of a delete-day range only when no batch is left in it (no hook change, no PocketBase deploy); late deletes merged into the rebuild set; no stats:full marker = audit read from the 30-day horizon; 60 s margin on the audit reads (the hook stamps at before its commit).
Fourth read (b865ba8): late delete no longer drops stored hours that still hold a batch (strict only for snapshot rows of a delete with at > run start); the batches read is cut into 3-day spans, sorted by created,id and fails OPEN (keeps the stored rows, run goes on); >500 surviving batches tested on real PocketBase.
KNOWN residual (coordinator decision 2026-12-12): a row resurrected by a race in an hour that also holds a surviving batch keeps the deleted batch's counts until a full pass succeeds; the alternative (drop-all) would undercount the common case. Not tested: a purge during the sorted batches read.
Evidence: test_stats_window 48 OK, test_stats_window_pb 19 OK, 37 stats mutants RED, 11 other modules OK on the laptop; NOT the full suite (443 by the loader, NAS only), no live run; why the 30-day call fails is still OPEN.

Step 5 (2026-12-12 15:50 laptop), dashboard 0.9.9 narrow stats window, build d010d42 (lane job-schedule, nothing pushed). Fifth independent read of f2347b8 answered:
F1 delete-day stamped in the 60 s before a run could commit after the stats snapshot and its hours were written back (probe: 24 hours); now checked like stored hours (kept only if a batch is left). F2 the batches check paged by OFFSET, so a purge between pages could skip rows and make an hour look dead; now keyset paging (created,id), red on f2347b8 on real PocketBase 0.40.6 with a purge between pages. F3 fail-open of that check now visible: /api/jobs batches_check {failed,last_error,last_at}; caveat recorded: if the check and the full pass both keep failing, delete-day hours can outlive the 7-day promise until the full pass succeeds or PocketBase's own 30-day purge.
Evidence: 34 non-frontend modules one by one OK, loader 448, 41 stats mutants RED. Not verified: full suite (NAS), any live run, effect size on the real call, why the 30-day call fails (still OPEN).
Health data point for this task: pb_read_age_s 60 at 15:12 laptop (14:12Z), hot_degraded 0, load1 6.51 (load avg 6.16/6.64/8.11), MemAvailable 2849 MB. A job run was in progress or had just ended: run 13:25:01Z to 14:10:22Z FAILED (PBUnreachable: timed out, 45 min), a new run was running at 14:13:22Z. Earlier runs 12:50:38 to 13:24:21 (timed out), 12:29:47 to 12:50:11 and 11:57:06 to 12:29:30 (remote end closed) all FAILED on the 30-day stats call. Earlier alert 57 at 12:53:51Z. Reading (coordinator): second data point that the 30-day call stalls PocketBase reads.

Step 6 (2026-12-12 16:12 laptop), dashboard build d522e55 (lane job-schedule, nothing pushed). Sixth independent read of d010d42 answered: F6.1 the keyset read of the batches that are left could loop for ever on rows whose stored created has no milliseconds (ties, cursor cannot pass): fixed with a cursor-must-advance guard and a 400-page cap (BatchesReadStuck, fail open, counted in /api/jobs batches_check); red on d010d42 on real PocketBase, 45 stats mutants RED, 34 modules OK, loader 452, NOT the full suite. Also: a delete stamped in the minute before a full attempt no longer waits 6 h.
Live data from poc-dev (read-only NAS look, 2026-12-12 about 16:10 laptop, relayed by the coordinator): /api/jobs runs of 20 to 45 min starting 17 to 60 s after the previous one ended; the last 5 runs ended ok False with 0 rows; 21 of 45 runs in 24 h failed; since_last_ok about 3.9 h; /api/units shows the same last_seen age (about 14200 s) for all 9 units, so the unit list is stale. Consistent with the 0.9.8 failure of the single 30-day stats call (cause still OPEN). NAS load1 was 8 to 10 from about 15:55 (syncthing IO wait). Reason to land 0.9.9 soon, after the PocketBase update (poc-dev) and an independent read of d522e55 only if the paging or margin code changes again.

Step 7 (2026-12-12 16:42 laptop), dashboard builds e9b5d3d (tolerant created parse) and cc38f06 (comment/docs only on top), lane job-schedule, nothing pushed. Sixth read of d522e55..e9b5d3d: no blocker; parse change correct (400,000 canonical inputs identical old vs new). Two findings: (3) pass 2 double counts a stored no-milliseconds row when a canonical row with a fraction sits in the same second: reproduced on real PocketBase 0.40.6, day batches 4, 4, 5, 6, 7, 8 over five runs for a quiet unit; pre-existing in pass 2, NOT fixed: waits for the read-only count of non-canonical created on poc-dev's pb_data clone (0 = known limit in the deploy doc, >0 = fix first); (4) the failing path of the old ValueError is the stats hook MIN/MAX(created) text parsed in _build for first_seen/last_seen, not the pass 2 watermark nor the rollup: docstrings and evidence corrected. Also: the pass 2 watermark is the normalized text and the filter is inclusive, so one no-ms row alone is re-read once per run, nothing skipped. Live state for context: NAS load1 5.6 to 10 during poc-dev's rehearsal wait, failing 25 to 45 min runs, pb_read_age_s swinging 7 to 59 inside a run (alerts at 56, 59), hot_degraded 0.

Superseded (Robert, interactive 09:06): "TASK-3263, TASK-3265, TASK-3266, TASK-3271 en TASK-3434 blijven Done omdat de dashboard-release 0.10.1 ze vervangt; wat daar niet bewezen is, laat ik vallen." Drafted by the coordinator, adopted by Robert as his own via the option 'Ja, zin is van mij'. Closed 2026-12-14 as superseded or landed in 0.10.1 (commit 67b73573a). Open ACs stay unticked: AC1 AC2 AC3 AC4 AC5. Evidence lives in the dashboard repo (docs/EVIDENCE-0.9.9-stats-window.md, HANDOFF.md section 15, VERSIONS.md); not re-verified today. Status stays Done, no AC ticked. Risk that stays: the open ACs are dropped without per-AC proof.
<!-- SECTION:NOTES:END -->

## Closure

Superseded 2026-12-14 by TASK-3439 (ADR-002): the 30-day \`/api/otgw-dash/stats\` call and its route are removed; per-unit hour queries replaced it.

### AC audit 2026-12-15

No AC is ticked: this task was closed as **superseded** by TASK-3439 (ADR-002), which removed the 30-day stats call; the measurement/deploy ACs are obsolete rather than met. The closure text above records the supersession.

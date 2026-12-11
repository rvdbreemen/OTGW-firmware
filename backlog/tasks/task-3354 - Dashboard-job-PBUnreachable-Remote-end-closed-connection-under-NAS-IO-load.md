---
id: TASK-3354
title: 'Dashboard job: PBUnreachable (Remote end closed connection) under NAS IO load'
status: To Do
assignee: []
created_date: '2026-12-10T06:25:13Z'
updated_date: '2026-12-11T09:20:32Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1259000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Since 2026-12-09 04:03Z the dashboard job fails intermittently with PBUnreachable: Remote end closed connection without response, while the NAS shows load 6.5 to 7.2 and 67 % iowait (syncthing is the biggest process, 0.2 GB RAM free). Task only, no fix decided. Options to weigh: retry with backoff per request inside a run, smaller pages in list_all, run the job when the NAS is quiet. The load itself is a NAS matter (coordinator and Robert).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Root cause of the closed connections named (PocketBase side or NAS IO), with evidence
- [ ] #2 Decision recorded: retry/backoff, page size, or leave to the NAS fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Added 2026-12-10 from the 0.9.2 deploy watch (dashboard docs/HANDOFF.md section 31): 54 of the last 100 job runs failed before the 0.9.2 deploy and 53 of 100 after it, almost all PBUnreachable (PocketBase closes the connection), plus one 429 Too Many Requests at 19:27Z that also failed the 15 minute aggregate run of that cycle. Same error class on 0.9.1 before the deploy (four in a row, 404 to 606 s each), so it is not a regression of 0.9.2. NAS at the time: 7.6 GiB RAM, 0.17 GiB free, 1.6 GiB swap in use, load1 about 6 that is I/O wait (57 %); largest resident sets Syncthing 1.66 GiB and PocketBase 0.78 GiB. PBClient does not retry a closed connection or a 429, so a failed request throws away the whole run (all-or-nothing commit). This is the retry/backoff option of AC #2: nothing decided yet; AC #1 (root cause, PocketBase side or NAS IO) still open, the memory pressure numbers above are evidence for the NAS side, not proof.

2026-12-11 decision and success criteria, written BEFORE the build so the criteria precede the result (source: dashboard-builder, accepted by the coordinator; relayed to otgw-docs, who measured nothing and ticks nothing). Decision: bounded retry on the dashboard's own idempotent PocketBase reads: 2 retries, 5 s then 15 s; writes are never retried. The NAS IO fix stays open as its own item. Baseline: 41 of 100 job runs failed in the 24 h to 2026-12-11 07:41, all PBUnreachable "Remote end closed connection"; earlier windows 54 of 100 (before 0.9.2) and 53 of 100 (after): 13 points of spread with no change; binomial noise at n=100 is about 10 points, so a difference under 15 points counts as noise. Measure: two consecutive 100-run windows after the deploy, against the 100 runs saved just before it, plus app counters in /api/jobs: PocketBase reads, retries attempted, succeeded, exhausted, run duration. Keep if both windows are 25 % or lower, the mean ok-run time is not up more than 25 %, and at least half of the retried reads succeeded. Drop (revert, leave to the NAS) if the rate stays at 31 % or higher, or run time or reads per run rise more than 25 % without a rate gain. 25 to 31 %: report, the coordinator decides. If the rate falls but fewer than half of the retried reads succeeded: report "rate fell, retry not shown to be the cause", no win claimed. Open observation, separate path, out of this task, cause unknown: gaps_30d totals 1,295 missing batches over 30 days on 7 units, 0.29 % of 439,557 stored (read 2026-12-11 07:41); not attributable to the NAS load. AC1 (root cause named with evidence) and AC2 (decision recorded) are not ticked: AC2 needs the result of this measurement and the coordinator's call.

2026-12-11 otgw-docs, BASELINE before the deploy of the retry, source: dashboard-builder (dashboard repo facts, read-only from dash_job_runs through the dashboard service account, 2026-12-11T08:27:37Z; otgw-docs measured nothing and ticks nothing). Last 100 runs before the deploy: window 2026-12-10T11:27:00Z to 2026-12-11T08:12:00Z, 100 finished, 58 ok, 42 failed = 42.0 percent. Failed: 38 PBUnreachable 'Remote end closed connection without response' (died after 304 to 619 s), 3 PBUnreachable 'timed out' (900 s, the stats read limit), 1 PBError 429 Too Many Requests (12 s, not touched by the retry). Ok-run time: mean 161.0 s, median 149.1 s, max 382.5 s; failed-run time mean 453.3 s. The earlier accepted baseline of 41 of 100 is the PBUnreachable part of the same kind of window. The criteria stay as written in the decision note above: keep at 25 percent or lower in both windows, ok-run mean not up more than 25 percent (at most 201 s), at least half of the retried reads succeeded; drop at 31 percent or higher or cost up without gain; 25 to 31 percent goes to the coordinator. New fact: the closed-connection failures cluster at 5 to 10 minutes into a run, so a retry re-reads from the start of that read; if the cause is read length, the retry will not help, and the retried_reads_ok counter (from /api/jobs pb_reads) will show it. Deploy of image b92389c (version 0.9.5) follows after the next job gap; dashboard-builder sends the instant of the recreate when it is done.

2026-12-11 otgw-docs, DEPLOY of the retry, source: dashboard-builder (his message, not checked by otgw-docs, nothing measured by me). Image b92389c (version 0.9.5): dashboard container recreated 2026-12-11T08:33:43Z to 08:34:51Z, new container StartedAt 2026-12-11T08:34:49Z. Guard read before the recreate (08:26:40Z, again by the gate at 08:33:27Z) and after (08:35:17Z) equal: armed True, guard_on False, reading_failed_since 0, no fail_closed_mode key. PocketBase container StartedAt unchanged 2026-12-10T07:49:42Z, restarts 0. /api/jobs pb_reads is live with retry_waits_s [5, 15]. Window 1 = the first 100 runs started at or after 08:34:49Z (about 24 h at 15 minute slots), window 2 the next 100; dashboard-builder sends both with the counters when they exist, and an early read after the first few hours. No AC ticked; AC1 (root cause) and AC2 (decision recorded: bounded retry, 2 retries, 5 s then 15 s) wait for the measured windows.

2026-12-11 otgw-docs, source: dashboard-builder (his message, not checked by otgw-docs, nothing measured by me). Window start moved: window 1 now starts at 2026-12-11T09:14:55Z, the container StartedAt of dashboard 0.9.6 (image ac9b98b, recreate 09:13:55Z to 09:14:57Z), and no longer at 2026-12-11T08:34:49Z (0.9.5). Reason: 0.9.6 is 0.9.5 plus a NaN fix (see TASK-3403) and keeps the retry code, the counters and the criteria unchanged. Window 1 is the first 100 runs started at or after that instant, window 2 the next 100. 0.9.5 ran from 08:34:49Z to 09:13:55Z only; the recreate reset its counters; at the last read before it the counters showed reads 305 and retried_reads 0 after the first run. Final numbers follow when the coordinator has the report. Commit ac9b98b is on lane/task-3354 in the dashboard repo, local, not pushed (his statement). No AC ticked.

2026-12-11 otgw-docs, source: dashboard-builder report, relayed by the coordinator (the coordinator read the hot-pass fields of /api/jobs read-only: passes 2, failed 0, fail_streak 0; the rest is dashboard-builder's, not checked by otgw-docs). Window 1 starts at 2026-12-11T09:14:55Z, moved there by the 0.9.6 recreate; counters at that instant: reads 251, retried_reads 0; the hot pass healed at 09:15:54Z. Apparent difference to the paragraph above, not resolved here: that paragraph relays reads 305 and retried_reads 0 as the last read before the recreate, this one relays reads 251 at the window start, although the recreate reset the counters; which read belongs to which instant is dashboard-builder's to confirm before the window numbers are used. Open on his side (placement here because PBUnreachable is this task's error; tell me if it belongs elsewhere): the 24 hour summary shows failed 42 with last_error PBUnreachable; his breakdown is awaited by the coordinator. No AC ticked.
<!-- SECTION:NOTES:END -->

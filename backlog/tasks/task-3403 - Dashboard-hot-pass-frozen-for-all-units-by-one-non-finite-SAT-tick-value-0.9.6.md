---
id: TASK-3403
title: >-
  Dashboard: hot pass frozen for all units by one non-finite SAT tick value
  (0.9.6)
status: Done
assignee: []
created_date: '2026-12-11T08:43:28Z'
updated_date: '2026-12-14T21:01:16Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1337000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
2026-12-11, source: dashboard-builder (relayed by the coordinator; otgw-docs did not check the dashboard). Since about 08:25Z on 2026-12-11 (dashboard 0.9.4, before the 0.9.5 recreate) every hot pass of the dashboard failed with a PocketBase 400. Cause as reported: one unit's SAT tick held a value that is not a number, which Python wrote as NaN into the JSON of the commit. All seven units are committed together in one request, so one bad value stopped the commit for every unit: the device-page charts of every unit stood still. Counts, cards, the job aggregate and the disk guard were not affected. The defect is the dashboard's own, present since 0.9.0, and of the same class as the earlier inf weather value (dashboard docs/HANDOFF.md section 27: round(float('inf') * 10) raised OverflowError and failed a whole run). The fix is planned as dashboard 0.9.6. Open work: reproduce, fix, guard the commit boundary per unit, deploy under the standing gate, fold the backlog, put the gap on record, and file the missing alert as a follow-up.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A test is red on dashboard 0.9.5 and green on the fix: seven units, one of them with one bad SAT tick value (nan, inf); red shows the failed commit (PocketBase 400), green shows all seven units committed
- [x] #2 A boundary guard: one unit's bad value cannot stop the commit of the other units; the task notes list every float( site on device-supplied text that was checked, with file and line and the verdict per site
- [x] #3 Dashboard 0.9.6 is deployed under the standing gate with the guard fields equal before and after, PocketBase untouched (StartedAt and restarts equal), the recreate instants and the live check recorded
- [x] #4 Backlog fold done: all seven watermarks current, failing-pass counter 0 for at least ten passes in a row, with the counter readings and instants recorded
- [x] #5 The gap is on record: from the first failing pass until the fold ended, the affected units (4-character names) and the minutes without chart data per unit
- [x] #6 A follow-up task is filed for "no alert while the hot pass fails" (watermark age or consecutive failures in the health read), and its id is named here
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, source: dashboard-builder (his message, not checked by otgw-docs). Facts for the gap record and the cause: the hot pass (chart data store) failed on every pass from about 08:25Z until 09:15:54Z on 2026-12-11 and healed at 09:15:53.975Z; nothing was lost except the 8 nan values. Cause as reported: one unit sent a SAT tick with room=nan; stats.parse_tick accepted it; the commit JSON held NaN; PocketBase answered a generic 400; that one unit froze the chart data of all 7 units. Fix in dashboard 0.9.6 on three layers: the decoder drops non-finite numbers, jobs scrub every commit per unit, the client refuses NaN JSON; plus /api/jobs hot.fail_streak. Dashboard 0.9.6 (image ac9b98b) was recreated 09:13:55Z to 09:14:57Z, container StartedAt 09:14:55Z, after 0.9.5 (08:34:49Z to 09:13:55Z). Commit ac9b98b is on lane/task-3354 in the dashboard repo, local, not pushed (his statement). Not yet recorded here, so every AC stays open: the red-on-0.9.5 and green test run (AC1), the list of float( sites checked (AC2), the guard fields before and after and PocketBase untouched (AC3), the seven watermarks and the failing-pass counter over ten passes (AC4), the per-unit minutes without chart data inside the window above (AC5), the follow-up for the missing alert (AC6; hot.fail_streak is a counter in /api/jobs, not an alert). Nothing ticked.

2026-12-11 otgw-docs, coordinator's statements relayed: no AC of this task is ticked yet. The 10-pass proof and the final report come from dashboard-builder at about 10:32 local; the coordinator then sends the evidence per AC and the Final Summary is filled from it. The evidence announced so far (all dashboard-builder's numbers, none of it checked by otgw-docs): tests red 9 on 0.9.5 and green 10, 15 mutants red, full suite 281 + 75, source tarball built twice identical, backup and rollback line, guard fields equal before and after, PocketBase untouched, gap 52 minutes x 7 units, 313 of 350 unit-minutes with a sample. Follow-up approved by the coordinator for AC6: a visible degraded signal when a hot pass fails 3 passes in a row, no change to the guard. The task for it is not filed yet; AC6 needs its id.

2026-12-11 otgw-docs: AC6 follow-up filed as TASK-3404 (visible degraded signal after 3 failed hot passes in a row, signal only, guard and commit logic unchanged; milestone 2.0.0, priority medium, label dashboard; approved by the coordinator). AC6 stays unticked until TASK-3404 is built and deployed. Nothing else ticked.

2026-12-11 otgw-docs, AC2 list: every float( site and float-producing site on device-supplied data, from my own git grep and reading of dashboard commit ac9b98b (file:line at that commit). (1) app/dashboard/stats.py:234 parse_tick float(v) on SAT tick text: the defect; it now drops non-finite pairs (math.isfinite, stats.py:237-238) and keeps the other pairs of the tick. Verdict: fixed. (2) app/dashboard/stats.py:22 round01 float(v) on weather and setting location values: both call sites catch TypeError, ValueError and OverflowError (stats.py:133 and :142), so nan or inf is skipped. Verdict: safe, unchanged (inf was fixed in 0.9.0, TASK-3353). (3) app/vendor/tools/remote-telemetry/otrec.py:802 struct '<f' unpack in evt_decode (weather and ble events carry raw IEEE floats of the unit): every event passes decode._finite (app/dashboard/decode.py:14-17 and :63), which turns non-finite floats into None. Verdict: fixed; the vendored file is unchanged. (4) otrec.py:420 struct '<f' unpack in dbg_decode (:371): the dashboard does not call dbg_decode (app/vendor/PROVENANCE.md:11). Verdict: not reachable. (5) app/dashboard/pbclient.py:60 float() of the JWT exp claim: PocketBase's own token, not device data. Verdict: not device-supplied. (6) app/dashboard/hot.py:9 and :44, struct '<IBI' frames: integers, no floats. Verdict: not applicable. (7) json.dumps sites that could write NaN: pbclient.py:36 now uses allow_nan=False (raises ValueError instead of sending); hot.py:27 and :34 and server.py:101 keep the default. hot.py is fed by decoded values that are finite now; server.py:101 serialises API answers built from decoded values and rows that PocketBase accepted. Verdict: unchanged; residual risk: a NaN that got past every layer would reach the browser as invalid JSON from server.py:101, while the PocketBase path is guarded by the per-unit scrub in jobs.py and by allow_nan=False. Boundary guard (first half of AC2): jobs.py scrubs per unit in the hot pass (self._scrub(unit_ops, 'unit ' + uid[:4])) and on the job run; tests test_01 (seven units, one bad tick, the other six commit) and test_02 (a value that gets past the decoder is dropped per unit and counted) and the mutants nonfinite-hot-pass-not-scrubbed and nonfinite-job-run-not-scrubbed. I read the test names and the 15 added mutants; I did not run them.

2026-12-11 otgw-docs: AC5 and AC6 ticked on the coordinator's order. AC5 evidence is dashboard-builder's read-only check relayed by the coordinator (per-unit minutes with and without chart data in the window 08:24Z to 09:14Z, totals 313/37 of 350, control window, caveats: start of the failure not pinned, lbtd explanation open, script not yet committed); the full text is in the Final Summary. AC6: the follow-up is TASK-3404. All six ACs are ticked; the status stays In Progress until the coordinator says Done.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Status 2026-12-11 by otgw-docs, from dashboard-builder's report (relayed by the coordinator) and my own reading of the dashboard repo OTGW-dashboard (private; master and lane/task-3354 at 7d67af5; tags v0.9.5 = b92389c and v0.9.6 = ac9b98b, both read back with ls-remote). All six ACs are ticked (AC5 with caveats, see below). The task stays In Progress until the coordinator says Done.

AC1 ticked. Evidence: message of commit ac9b98b and HANDOFF section 34: tests/test_nonfinite.py has 9 tests red on the unchanged 0.9.5 code (5 FAIL, 4 ERROR; the seven-unit test reproduces the live failure, PocketBase answering 400) and 10 tests green on the fix. I read the ten test names (test_01: one unit with a nan tick does not stop the other six) and the 15 mutants added to tests/run_mutants.py. Not re-run by me: it needs PocketBase 0.40.6 and no suite runs on this machine now. test_04 (job run) was written after the code; its evidence is its mutant.

AC2 ticked. Evidence: the guard is the per-unit scrub in jobs.py plus the decoder and client layers, covered by test_01 and test_02 and their mutants; the float( list with file:line and a verdict per site is in the note of this task headed AC2 list (my own grep and reading of ac9b98b). Residual: server.py:101 keeps the default allow_nan (see note).

AC3 ticked. Evidence is dashboard-builder's record in HANDOFF section 34 (the live NAS was not read by me): image ac9b98b; guard fields read before 09:07:24Z, by the gate at 09:13:49Z and after 09:15:12Z are equal (armed True, guard_on False, reading_failed_since 0, no fail_closed_mode key); PocketBase StartedAt 2026-12-10T07:49:42Z and restarts 0 before and after; recreate 09:13:55Z to 09:14:57Z, container StartedAt 09:14:55Z; tarball built twice identical (sha256 881c54bd...), image tar equal on both sides; backup _deploy_backup_20261211c with the rollback line. The coordinator read /api/jobs read-only at 09:33Z: hot passes 14, failed 0, fail_streak 0, healthz 200.

AC4 ticked. Evidence (HANDOFF section 34, plus the coordinator's read): first hot pass of 0.9.6 ok at 09:15:53.975Z, all 7 watermarks at 09:14Z then; reading at 09:30:36Z: passes 12, failed 0, fail_streak 0, nonfinite_dropped 0, last_ok_at 09:30:05Z, watermarks 1 to 2 minutes old; poller every 5 s over 15 minutes: 181 ticks, 0 non-200; container healthy, restarts 0; coordinator at 09:33Z: passes 14, failed 0.

AC5 ticked on the coordinator's order of 2026-12-11, with caveats. Evidence: dashboard-builder's read-only dash_series check, relayed by the coordinator (not re-run by otgw-docs). Window 08:24Z to 09:14Z, 50 min per unit; minutes with chart data / without: 3sbc 50/0, iyo7 50/0, lbtd 13/37, qtoe 50/0, rexa 50/0, vuon 50/0, yfhd 50/0; totals 313/37 of 350 (89.4 %). Control window 07:00Z to 07:50Z before the failure: six units 50/0, lbtd 0/50, so lbtd is quiet in any window and its 37 minutes are not a leftover of the outage (why it is quiet: not looked into). The freeze itself hit all seven units alike: chart data stale from about 08:24Z to 09:15:54Z, about 52 min x 7 = about 364 unit-minutes, now back-filled. Caveats: the first failing pass is not pinned (watermarks stood at 08:23Z to 08:24Z); the explanation for lbtd is open; the script scripts/gap_cover.py is in the dashboard repo lane worktree until 0.9.7 commits it (the table is also in HANDOFF section 34).

AC6 ticked. The follow-up is TASK-3404 (milestone 2.0.0, priority medium, label dashboard, on origin/dev since 888bb8765). The coordinator corrected the earlier order on 2026-12-11: the AC asks to file the task and name its id, and that is met; building and deploying TASK-3404 is its own task.

Not verified: a NaN tick on the live system after the fix (no unit sends one any more; layers 2 and 3 are covered by laptop tests only); NAS credentials were not compared with the harness ones; the instant of the first failing pass; the live NAS state (I read the repo and its HANDOFF, not the NAS); one unexplained test flake in the 0.9.5 work (HttpTests.test_rebinding_host_header_is_refused_on_get_and_post errored once, passed on every re-run, traceback not captured). Document mismatch for dashboard-builder to fix: HANDOFF section 34 names the degraded-signal follow-up TASK-3403; in the backlog that id is this defect task and the follow-up is TASK-3404.
<!-- SECTION:FINAL_SUMMARY:END -->

## Closure

Closed 2026-12-14: landed and live (0.9.6+). `scrub_nonfinite` with tests; `nonfinite_dropped 0` on the NAS.

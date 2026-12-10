---
id: TASK-3337
title: >-
  Dashboard stats: gaps count missing seq inside one boot run, a reboot is not a
  gap (seq is seeded with epoch seconds shifted 20 bits per boot)
status: Done
assignee: []
created_date: '2026-12-09T22:17:28Z'
updated_date: '2026-12-10T21:00:36Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1256000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-09 on the NAS (read-only): gaps_30d and the Stats gap panel show 10^9 to 10^11 missing uploads per unit. Cause: the firmware seeds seq once per boot with (epoch seconds << 20) and counts +1 per record, RAM only (RemoteTelemetryDevice.h:286, :1346, :355, identical in beta.558, .574, .580). The dashboard pass 1 (otgw_dash_routes.pb.js, GET /api/otgw-dash/stats) computes max_seq - min_seq + 1 - n per unit, stream and UTC hour (jobs.py:44), so each reboot inside an hour adds (previous uptime in seconds << 20). Evidence: big hours match reboot spacing in 13 of 14 consecutive pairs; the 5 small gap-hours of yfhd7szw53 (5 to 30) are real losses. Fix: hook only, group pass 1 additionally by the boot run CAST(seq AS INTEGER) / 1048576 so the existing per-row sum counts missing seq inside one boot only. No firmware change (the seed is what keeps seq unique across reboots without flash writes). Local commit only; deploy needs Robert's explicit yes with a pb_hooks backup first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Pass 1 groups by boot run (seq >> 20): a reboot inside the hour adds 0 to gaps, a loss inside each boot is still counted; 3 tests in tests/test_pb_seq_boot_gap.py in OTGW-dashboard, red on master bdc17ea (3145727995 != 0), green after the change
- [x] #2 Two mutants in OTGW-dashboard tests/run_mutants.py go RED: pass 1 without the boot run key, and a boot run key that is per record
- [x] #3 Full suite green on the lane/gaps worktree (python unittest discover plus node test), skipped counts reported; old and new pass-1 query timed on a synthetic 30-day volume, result and 'not measured on real data' written in docs/HANDOFF.md
- [x] #4 docs/api.md gaps_30d says missing seq numbers within one boot run; HANDOFF records deploy order, rollback and the not-checked cases (boot over 2^20 records, a fixed fallback clock at seed time)
- [x] #5 Local commit only: no push, no deploy, no NAS write; the deploy decision is Robert's (pb_hooks backup first)
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Fixed and live. Pass 1 of GET /api/otgw-dash/stats groups by boot run (seq >> 20), so a reboot inside an hour adds 0 to gaps_30d; hook only, no image change. Evidence per AC (OTGW-dashboard repo; numbers are the recorded ones, NOT re-run in this session):
#1 tests/test_pb_seq_boot_gap.py, 5 tests (the AC asked 3), red on the hook of bdc17ea (3145727995 != 0), green after. docs/HANDOFF.md section 26.
#2 mutants pass1-without-the-boot-run-key (RED on test 2) and pass1-boot-run-key-is-per-record (RED on test 3); 20 of 20 RED together with the map mutants. HANDOFF 26; docs/DEPLOY-0.9.0.md section 8.
#3 full suite 238 -> 243 tests OK on the lane, 0 skipped, node 7 of 7; again on the combined build ccc2356: 288 tests OK, no skipped line (DEPLOY-0.9.0 section 8). Synthetic timing of the extra GROUP BY key: old 8.08 s, new 8.99 s median (x1.11), 'not measured at live volume' written (HANDOFF 26).
#4 docs/api.md gaps_30d says missing seq numbers within one boot run (lines 56 and 71); HANDOFF 26 records deploy order, rollback and the not-checked cases (boot over 2^20 records, a clock that goes backwards at seed time).
#5 held at build time (local commit only), then deployed under Robert's go of 2026-12-10 (HANDOFF section 29: hook live the same day, PocketBase stop window 129 s).
Live check, read-only GETs, 2026-12-10 evening: gaps_30d min 0 and max 620 over 7 units (was 10^9 to 10^11); the hook on the NAS has sha256[:16] eb8e4001ba0ebb44, equal to HANDOFF 29. Not verified: HANDOFF 26 'Not checked' (a) to (e).
<!-- SECTION:FINAL_SUMMARY:END -->

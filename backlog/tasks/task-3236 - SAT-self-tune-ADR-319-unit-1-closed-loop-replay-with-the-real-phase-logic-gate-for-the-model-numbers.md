---
id: TASK-3236
title: >-
  SAT self-tune ADR-319 unit 1: closed-loop replay with the real phase logic
  (gate for the model numbers)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T22:09:55Z'
updated_date: '2026-12-06T23:04:15Z'
labels:
  - sat
  - self-tune
  - adr-319
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1234000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-319 unit 1 of 4, milestone 2.0.0 (Robert 2026-12-03 23:06 'Scope 2.0.0'; 23:04 'Bouw het gewoon'). Extend scripts/sat_selftune_replay.py so the decision runs through the REAL compiled satTuneCloseDay() phase logic plus the ADR-319 day-part rule, on the 10 field runs of OTGW-field-data/_comms/selftune_sweep_2026-11-29 and the stitched indigo series. Design note: OTGW-field-data/_comms/selftune_daypart_design_2026-12-03.md sections 3, 5.2 and 6. The tuner-level model had no phase veto; this replay decides whether the decide rate holds.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Replay compiles the real satTuneCloseDay() of today's code and reports per run: decide count, sign, step/needed, reason histogram (phases_disagree, inside_band)
- [x] #2 Same replay on the ADR-319 rule reports the same columns; old vs new table in the task notes
- [x] #3 Decide rate with the real phase veto is stated next to the model's (design note section 6); if it collapses (fewer than half the model's decisions) the coordinator is told before unit 2 lands (entry 303 question)
- [x] #4 Script and outputs committed with the command line in the task notes
- [x] #5 Report, with the real phase logic, how often a house that is already right is moved at 6 h against 12 h (paired seeds, >=300 runs, spread)
- [x] #6 Report the decide rate with and without the ADR-228 veto, and how often few_parts holds at 6 h
- [x] #7 Report per after-step variant (empty, Sweep v4 shift, lag-scaled shift, wait 24 h) days to within 0.1, reached %, overshoot and direction changes, per thermal lag (first-order and two-mass), each number labelled model or measured
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 23:5x re-cut (otgw-architect, per coordinator 23:44/23:46/23:47/23:51): main candidate is ADR-320 = Robert's Sweep v4 (6 counted hours; decide with >=6 counted hours over >=2 day-parts; after a step shift stored hours by step x shape/4 and keep them, next decision after 2 new counted hours; cap 0.20 per Robert DM 'A'; ADR-228 phase veto kept; day-part by hour start, midpoint as variant). Comparison: ADR-319 variant (12 h, emptied). Method = the architect's validation points a-h relayed by the coordinator 23:51 (closed loop with simulated plant and the real tuner, thermal lag per entry 168, lag-scaled shift and wait-24h candidates, correlated weather, veto on/off, loss criteria agreed before the run). Entry 552 asks for this replay before a shorter window; it gates TASK-3237.

01:04 harness pushed to origin/dev dc7e5f85a (8dff10b6c + dc7e5f85a): scripts/sat_selftune_closedloop.py (rev A sha e0ec8f18, rev2 with the no-tuning cell 132df093), replay driver fields, tests/test_sat_selftune_closedloop.py. Evidence: proofs rerun on the final plant GREEN rc=0 (P1 300 hour rows 0 mismatches, P2 8 cases 672 h 17-24 compiled steps 0 mismatches), mutants band RED 303, step RED 392, float-vote RED 586 (logs proofs_*.log). Plant: F1 plain-mean c*, F2 AR sd 0.6 from the 73 h run (day-mean sd 0.57, df 3) plus marcel (0.73, df 1), rho 0.6 assumed; plant check NOW on the fine house P(no step in 28 counted h) 0.54/0.52/0.38/0.24 at sd 0/0.3/0.6/1.0 (real: 0 steps), NOW steps in 46 pct of 2-day windows at sd 0. Criteria amended 00:47 sha 0048add0 (v1 97c599d8 kept). rev2 reproduces rev A cell by cell (10 runs, 22 cells, L66, identical raw arrays). Full tests folder not run (Robert's rule: NAS); evaluate --quick 110 checks 0 failed; the two test files green on the rebased tree. Evidence list: OTGW-field-data/_comms/selftune_closedloop_2026-12-04/MANIFEST.sha256. NAS grid A-F pending (bench-tester). No verdict yet.

2026-12-06 23:5x otgw-poc-dev, AC write-up from the reports read this session: OTGW-field-data/_comms/selftune_closedloop_2026-12-04/nas_reports/REPORT_nas_full_sd0.6_with_notune.md (sd 0.6, lags L66 + L2M), REPORT_nas_full_L0L22_with_notune.md (L0, L22), sd 0 / 0.3 / 1.0 / 2.0 siblings, copies of /volume1/docker/otgw-bench/grid3236/render/ (sha256 in MANIFEST_nas_reports.sha256, copied by otgw-docs). All MODEL numbers (plant = model, noise from one 73 h run), 300 runs per house, 4 houses (3 needy + fine marcel b452), same draws for every cell (paired), horizon 14/28 d, criteria fixed before the run (sha256 0048add0). Proof that the port equals the compiled block: proofs_*.log (P1 300 hour rows 0 mismatches, P2 8 cases 672 h 0 mismatches, mutants RED), see the 01:04 note.

Old vs new at L66 / L2M, sd 0.6 (reach14 = needy reach within 14 d %, median days, overshoot 14 d, direction changes 14 d, fine house moved 14 d %, decide rate per evaluation): NOW ADR-260 compiled rule 33 / 18.9 / 0.03 / 0.4 / 60 / 0.14 (L2M 33 / 19.4 / 0.01 / 0.6 / 54 / 0.13); ADR-319 as accepted (W12 empty veto midpoint) 92 / 4.3 / 0.18 / 0.6 / 45 / 0.02 (L2M 75 / 4.3 / 0.07 / 0.6 / 37 / 0.02); no tuning: reach 0, nothing moves. Variants (L66 | L2M): W6 empty 100 / 2.3 / 0.43 / 3.3 / 76 | 92 / 2.4 / 0.19 / 5.7 / 61; W6 shift 100 / 1.2 / 0.71 / 3.9 / 78 | 97 / 1.3 / 0.28 / 7.3 / 63; W6 shift_lag 91 / 1.5 / 0.18 / 9.6 / 54 | 91 / 1.5 / 0.18 / 9.6 / 54; W6 wait24 96 / 5.0 / 0.21 / 1.8 / 64 | 84 / 5.1 / 0.11 / 2.5 / 57; W12 shift 100 / 1.8 / 0.41 / 1.0 / 48 | 87 / 1.9 / 0.12 / 1.0 / 39; W12 shift_lag 77 / 2.3 / 0.07 / 0.9 / 34 | 77 / 2.3 / 0.07 / 0.9 / 34; W12 wait24 84 / 7.2 / 0.09 / 0.4 / 40 | 68 / 7.2 / 0.05 / 0.4 / 35. L22 and L0 for the rows above: REPORT_nas_full_L0L22_with_notune.md. Per-run arrays: raw_*.npy on the NAS.

AC3: decide rate with the real phase veto against without it (same plant): W12 empty mid 0.02 with, 0.03 without; W6 empty start 0.07 / 0.07; phases_inside hold share 0.00-0.03 in every veto cell, so the ADR-228 veto removes about nothing of the decisions; it does not collapse (nothing near half). Design-note model (section 6) counted decisions per 10 sweep runs (W12 1, W6 7), a different unit than this per-evaluation rate; the ratio W6/W12 here is 0.07-0.14 against 0.02-0.03 (3 to 7 times), same direction as the model's 7 times. Coordinator told: ADR-320 was decided on this table (Robert 'B', entry 591). AC5 (house already right moved, 6 h against 12 h, mid-point, empty after a step, veto on, L66 | L2M, 300 paired runs per house, spread = binomial se of 300 runs about 2.9 points at 50 %, computed here): W6 76 | 61 against W12 45 | 37. AC6: few_parts holds at 6 h: 0.13 of evaluations (W6 empty mid), 0.09 (shift), 0.12 (wait24); at 12 h 0.00; decide rate with and without veto: see AC3.

AC4 (2026-12-06 23:5x): script = scripts/sat_selftune_closedloop.py (+ tests/test_sat_selftune_closedloop.py) on origin/dev, commits 8dff10b6c and dc7e5f85a. Command lines of the NAS runs (read this session from the copies in OTGW-field-data/_comms/selftune_closedloop_2026-12-04/nas_reports/, sha256 in MANIFEST_nas_reports.sha256): grid_startA.sh: 'python3 -I scripts/sat_selftune_closedloop.py grid --out /out --tag nas_full_sd0.6 --reps 300 --chunk 25 --lags L66,L2M --cells full --sd 0.6 --workers 3 --normalprio --profiles-in profiles.pkl' (docker otgw-bench-py312-gxx:2026-11-21b, --network none); grid_chain.sh: the same with tags nas_notune (--cells notune, rev2 input), nas_full_L0L22 (--lags L0,L22), nas_sens_sd1.0 / sd0.3 / sd0 (--sd 1.0 / 0.3 / 0), nas_stress_sd2.0 (--sd 2.0); render_chain.sh + render3236.py merge the 'no tuning' row into each report. Outputs (REPORT_*.md, verdict.json, raw npy) are in OTGW-field-data/_comms/selftune_closedloop_2026-12-04/ and nas_reports/ (not in git: OTGW-field-data is not a repository; integrity = MANIFEST sha256) and on the NAS /volume1/docker/otgw-bench/grid3236/. NOT verified by me: a re-run of the grid (I read reports and scripts, I did not run them).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Evidence per AC (all MODEL numbers, plant = model with day-offset noise from one 73 h run; none of it is field data). AC1+AC2: the port in scripts/sat_selftune_closedloop.py is proven equal to the compiled block on today's rule (P1 300 hour rows 0 mismatches, P2 8 cases 672 h 0 mismatches, mutants band/step/float-vote RED, 8dff10b6c, dc7e5f85a); old (ADR-260) against ADR-319 at sd 0.6, L66: needy reach in 14 d 33 % against 92 %, median 18.9 against 4.3 days, overshoot 0.03 against 0.18, right house moved 60 % against 45 % (L2M 54 against 37). AC3: decide rate with against without the ADR-228 veto 0.02 / 0.03 (W12), 0.07 / 0.07 (W6): no collapse. AC4: script on origin/dev, NAS command lines in the notes. AC5/AC6: right house moved at 6 h 76 % (L2M 61) against 12 h 45 % (37), 300 paired runs per house, binomial se about 2.9 points; few_parts holds 0.09-0.13 of evaluations at 6 h, 0.00 at 12 h. AC7: per after-step variant and lag in the notes. Source reports: OTGW-field-data/_comms/selftune_closedloop_2026-12-04/nas_reports/ (6 reports + verdict.json, MANIFEST_nas_reports.sha256, sha256sum -c OK by otgw-docs, copies of /volume1/docker/otgw-bench/grid3236/render/). The result fed ADR-320 (Accepted B, Robert entry 591). NOT verified: a re-run of the grid by me (I read reports and scripts); the noise level (one multi-day run, df 3); any field behaviour (TASK-3239); full tests folder.
<!-- SECTION:FINAL_SUMMARY:END -->

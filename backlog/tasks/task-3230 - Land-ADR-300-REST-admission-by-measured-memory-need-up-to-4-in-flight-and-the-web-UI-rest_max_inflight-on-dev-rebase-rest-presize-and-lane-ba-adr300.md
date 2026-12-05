---
id: TASK-3230
title: >-
  Land ADR-300 REST admission by measured memory need (up to 4 in flight) and
  the web UI rest_max_inflight on dev: rebase /rest-presize and lane/ba-adr300
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T19:06:00Z'
updated_date: '2026-12-05T05:17:00Z'
labels:
  - firmware
  - rest
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1231000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-300 (Accepted 2026-11-26, supersedes ADR-165) is not implemented on origin/dev: git grep REST_RULE_BNEED|REST_RULE_FNEED_BASE|restrule|restrmax = 0 hits in src and tests; restAPI.ino:46-47 still has REST_MAX_INFLIGHT 2 (ADR-165) and restEffectiveInflightCap() (restAPI.ino:88-98) is the old maxblock tier clamp; no commit since 71bf37997 touches the gate; tests/test_rest_admission_rule.py and tests/webui/api-queue-limit-adr300.test.mjs are absent; rest_max_inflight is not in src. The work exists on two local s: lane/rest-presize (wt-d3-rest, 4 commits for TASK-3104: e91a3eef3 presize otmonitor stream 2048 B, 2e925c2b0 prerelease switches and statistics restrule/restrmax, bda0d48d8 sample window through the platform shim, 53cad7c09 admission by measured memory need up to 4 in flight, beta.453; base 71bf37997, 717 behind) and lane/ba-adr300 (2 commits for TASK-3109: 053dd7178 v2 API queue takes its in-flight limit from rest_max_inflight in /api/v2/health, bb9dc30fc apply once where fetchConn first sees the health answer; 715 behind). Robert decided on 2026-12-03 to keep the lane. Plan: rebase both on origin/dev in a fresh worktree (version banners per hunk via bin/bump-prerelease.sh, one new bump), host tests red on origin/dev and green on the rebased code, evaluate --quick, then a build slot and a bench request through the coordinator. Robert: keep lane. wt-d3-rest keeps its uncommitted task-3104 note; the coordinator assigns who commits it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Rebased on origin/dev: the 4 TASK-3104 commits and the 2 TASK-3109 web UI commits land as a clean series; no ADR-165 tier clamp left next to the new gate
- [x] #2 Host tests red on origin/dev and green on the rebased code: tests/test_rest_admission_rule.py, test_rest_cap_override.py, test_rest_force_starved_key.py, test_rest_gate_diag.py and tests/webui/api-queue-limit-adr300.test.mjs
- [x] #3 python evaluate.py --quick shows no new FAIL; one prerelease bump via bin/bump-prerelease.sh
- [ ] #4 esp32-combo build from the pushed HEAD and a bench run by the bench-tester (githash reported, /api/v2/health shows rest_max_inflight, held-request test under the new cap)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 21:2x Rebase done in wt-adr300 (lane/adr300-t1 on origin/dev): rest-presize content (e91a3eef3 2e925c2b0 bda0d48d8 53cad7c09) + web UI part of lane/ba-adr300 (v2.js, tests/webui/api-queue-limit-adr300.test.mjs) applied by 3-way diff; conflicts only in banners (kept dev), the two include blocks (both kept) and restAPI.ino remoteTelemetryEvRest vs restGateDone (both kept, own #if each). Fixture fix: tests/fixtures/web_file_scheduling.cpp gets a restGateReleaseNote() stub (the real restSlotRelease() now calls it). RED on origin/dev code (new tests copied in): test_rest_admission_rule, test_rest_cap_override, test_rest_force_starved_key, test_rest_gate_diag = 4/4 files FAIL; api-queue-limit-adr300.test.mjs 0 pass / 8 fail. GREEN on the merged tree: same 4 files PASS (3, 9, 4, 9 tests), node test 8/8, test_web_file_scheduling PASS, evaluate --quick 0 failed. Full python scripts/run_tests.py: one FAIL, test_flash_migrate_restore_retry at exactly 520.0 s (timeout under CPU load); alone the same test PASSES (12 tests, 274 s), and it PASSES in wt-land (147 s family run). Not verified: no firmware build yet, no bench (needs build slot after poc-dev 3217/3213; bench-tester 09 does the REST sweep N=2..8).

01:59 Bench result on .76 (build 527, reported by the coordinator from the bench-tester, source: his message 01:58; I did not see the raw logs): arm X (restrule=0 restcap=2) ran 28.5 min, 285 samples, clean. Arm Y (no knobs) ran 41 min, 504 samples, 0 non-200 answers, no bad_alloc, no panic, minimum free heap seen 5656 B. n=1 per arm. The earlier idle hang did NOT reproduce in either arm, so the gate hypothesis (ADR-300 admission) is neither proven nor refuted. Maintainer-side decision (coordinator): nothing from 3230 is pushed; the task stays In Progress. INFER, not proven: 5656 B lies between the 5120 B and 8192 B levels of ADR-030's heap ladder, so the run did touch the low-heap region without failing. UNVERIFIED: how many earlier runs hung out of how many (the rate decides how many clean runs are evidence); the task file does not say.

2026-12-05 03:0x EVIDENCE (otgw-dev, wt-3230, lane/task-3230 rebased on origin/dev 80da81983, banner beta.554 -> beta.555 via bin/bump-prerelease.sh in the code commit af30a2f50). AC1: the 3 lane commits (ADR-300 REST admission + web UI follows rest_max_inflight, test_stream_size_hint presize fix, liveness host test) cherry-picked as a clean series; TASK-3235's nothrow commit stayed out (own task); no ADR-165 tier clamp left next to the gate (the code commit replaces it). AC2 RED on origin/dev code (OTGW_RESTAPI_INO=OTGW-field-data/_comms/restAPI.dev3230.ino): test_rest_admission_rule FAILED failures=5 skipped=2; test_rest_gate_diag FAILED failures=4 of 9; test_rest_force_starved_key ERROR (the function does not exist on dev). GREEN on the lane: test_rest_admission_rule 3/0, test_rest_force_starved_key 4/0, test_rest_gate_diag 9/0, test_rest_gate_liveness_3230 5/0, test_rest_cap_override OK, test/host/build_and_run_stream_size.ps1 ALL PASSED, tests/webui/api-queue-limit-adr300.test.mjs 8/0 (one file per call). AC3: evaluate --quick 104 passed 0 failed (OTGW-field-data/_comms/eval_3230.txt), one bump. AC4 (combo build + bench) open: build #5 is shared with origin/dev tip, start word from the coordinator.

2026-12-05 04:3x otgw-dev ADR-300 B2 (coordinator decision 04:00): rest_max_inflight in /api/v2/health is now restAdvertisedInflight() = the memory rule verdict at that moment (RGR_NONE: base cap, else 1); the web UI follows every health answer (applyRestLimit no longer settles once). Why: bench #5 on .63 showed 40/40 steady-state samples at free 19736..22240 B < 22528 and page 503 up to 13 of ~40 although cap 2 vs 4 made no difference (capsweep.json, gate_cap 0); gate_block (maxblock < 8192, checked before the free-heap test) is the booked reason for most refusals, transient while the first request holds its cbuf (min_block 6644). Host tests: tests/test_rest_advertised_inflight_3230.py 4/4 green; red on the 9e9789794-behaviour mutant (health = base cap, '4 != 1' on the .63 point; _comms/b2_red_mutant.txt) and red on the code before B2 (function absent); tests/webui/api-queue-limit-adr300.test.mjs 9/9 green, 5 fail on the old v2.js (_comms/b2_ui_red.txt). evaluate --quick 105 passed 0 failed; webui folder one file at a time: 139 files, 3 failing = v2-undefined-names (acorn not installed locally), settings-help + settings-help-pack-keys-2927 (satcurveselftune help 485 chars / number 20 missing in packs: dev content, my diff does not touch those files). PROPOSED ADR-300 amendment text for Robert (no ADR edit made): 'Exceptions, replace the last bullet: rest_max_inflight reports the number of API calls the memory rule admits at the moment of the health answer: the base cap (REST_MAX_INFLIGHT; a prerelease build: the restcap override) while maxblock >= 8192 and freeheap >= 8192 + 14336 hold, otherwise 1. The web UI follows every health answer.' Not verified: any hardware behaviour of B2 (bench on build #6 pending), the 503 rate of the page with B2.

Bench #6 (bench-tester, 2026-12-05 04:40-06:13), build 2.0.0-beta.557+c4461e3, OTA on .63 then .76, githash confirmed, settings diff none, no crashlog, 15 min heap watch clean. Benched src/ tree is identical to the pushed 407b57ae3 (git diff --quiet c4461e3d7 407b57ae3 -- src/ exit 0). Evidence: OTGW-field-data/bench-{63,76}/2026-12-05_557_c4461e3/ and _builds/2.0.0-beta.557+c4461e3.md.

FACT rest_max_inflight follows the rule: 40 of 40 samples (20 per unit) match '1 when maxblock<8192 or free<22528, else 4'. .63: 4 x19, 1 x1 (free 20792, maxblock 12276); .76: 4 x20. Page vs health: 306 of 306 requests on .63 (8 runs) were sent with in flight at or below the page limit at that moment (limit 2 x44, 1 x262); .76 page max in flight 3 with limit 4. .63 page 503 per load 2 of 37, 2 of 36, 4 of 39, plus 1,8,2,2,2,2,2,2 of ~38 in 8 traced runs (555: 10, 10, 8 of 44, 42, 40; one outlier 27 of 56 in the first 557 run 3 is explained below).

FACT the device counter rest503 under-counts what the page sees: in traced run 2 six of eight 503 had body 'low heap' (sendApiBusy(F("low heap")) in restAPI.ino does not increment iRest503Count or the gate counters; only the gate at the concurrency check does). INFER the 25 uncounted 503 of the first run 3 are the same low-heap guards (hd_min_max_block 7668 < 8192); that run itself did not reproduce. A counter for these refusals goes to otgw-dev (coordinator).

AC4 stays open: githash, health field, 40/40 rule match and page-vs-limit are evidenced above, but no held-request test under the new cap was run on 557 (only the 555 concurrency bursts and capsweep, where the cap did not matter), and the .76 low-heap branch was never reached (free ~34 KB, maxblock 16-23 KB, no refusal below 8192).
<!-- SECTION:NOTES:END -->

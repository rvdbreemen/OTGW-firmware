---
id: TASK-3230
title: >-
  Land ADR-300 REST admission by measured memory need (up to 4 in flight) and
  the web UI rest_max_inflight on dev: rebase /rest-presize and lane/ba-adr300
status: To Do
assignee: []
created_date: '2026-12-03T19:06:00Z'
updated_date: '2026-12-04 00:58'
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
- [ ] #1 Rebased on origin/dev: the 4 TASK-3104 commits and the 2 TASK-3109 web UI commits land as a clean series; no ADR-165 tier clamp left next to the new gate
- [ ] #2 Host tests red on origin/dev and green on the rebased code: tests/test_rest_admission_rule.py, test_rest_cap_override.py, test_rest_force_starved_key.py, test_rest_gate_diag.py and tests/webui/api-queue-limit-adr300.test.mjs
- [ ] #3 python evaluate.py --quick shows no new FAIL; one prerelease bump via bin/bump-prerelease.sh
- [ ] #4 esp32-combo build from the pushed HEAD and a bench run by the bench-tester (githash reported, /api/v2/health shows rest_max_inflight, held-request test under the new cap)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 21:2x Rebase done in wt-adr300 (lane/adr300-t1 on origin/dev): rest-presize content (e91a3eef3 2e925c2b0 bda0d48d8 53cad7c09) + web UI part of lane/ba-adr300 (v2.js, tests/webui/api-queue-limit-adr300.test.mjs) applied by 3-way diff; conflicts only in banners (kept dev), the two include blocks (both kept) and restAPI.ino remoteTelemetryEvRest vs restGateDone (both kept, own #if each). Fixture fix: tests/fixtures/web_file_scheduling.cpp gets a restGateReleaseNote() stub (the real restSlotRelease() now calls it). RED on origin/dev code (new tests copied in): test_rest_admission_rule, test_rest_cap_override, test_rest_force_starved_key, test_rest_gate_diag = 4/4 files FAIL; api-queue-limit-adr300.test.mjs 0 pass / 8 fail. GREEN on the merged tree: same 4 files PASS (3, 9, 4, 9 tests), node test 8/8, test_web_file_scheduling PASS, evaluate --quick 0 failed. Full python scripts/run_tests.py: one FAIL, test_flash_migrate_restore_retry at exactly 520.0 s (timeout under CPU load); alone the same test PASSES (12 tests, 274 s), and it PASSES in wt-land (147 s family run). Not verified: no firmware build yet, no bench (needs build slot after poc-dev 3217/3213; bench-tester 09 does the REST sweep N=2..8).

01:59 Bench result on .76 (build 527, reported by the coordinator from the bench-tester, source: his message 01:58; I did not see the raw logs): arm X (restrule=0 restcap=2) ran 28.5 min, 285 samples, clean. Arm Y (no knobs) ran 41 min, 504 samples, 0 non-200 answers, no bad_alloc, no panic, minimum free heap seen 5656 B. n=1 per arm. The earlier idle hang did NOT reproduce in either arm, so the gate hypothesis (ADR-300 admission) is neither proven nor refuted. Maintainer-side decision (coordinator): nothing from 3230 is pushed; the task stays In Progress. INFER, not proven: 5656 B lies between the 5120 B and 8192 B levels of ADR-030's heap ladder, so the run did touch the low-heap region without failing. UNVERIFIED: how many earlier runs hung out of how many (the rate decides how many clean runs are evidence); the task file does not say.
<!-- SECTION:NOTES:END -->

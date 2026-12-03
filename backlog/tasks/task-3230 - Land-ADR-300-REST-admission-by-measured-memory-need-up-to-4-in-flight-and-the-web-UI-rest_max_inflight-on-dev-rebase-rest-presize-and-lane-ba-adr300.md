---
id: TASK-3230
title: >-
  Land ADR-300 REST admission by measured memory need (up to 4 in flight) and
  the web UI rest_max_inflight on dev: rebase /rest-presize and lane/ba-adr300
status: To Do
assignee: []
created_date: '2026-12-03T19:06:00Z'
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

---
id: TASK-3443
title: 'Dashboard graph: separate thermostat, SAT and BLE room-temperature sources'
status: Done
assignee:
  - '@myself'
created_date: '2026-12-14T22:10:28Z'
updated_date: '2026-12-15T06:55:07Z'
labels:
  - dashboard
  - graph
  - telemetry
dependencies: []
ordinal: 1370000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The device chart currently puts thermostat OpenTherm MsgID 24 and the SATTICK room value in one series, so a change of source can look like a room-temperature jump. Plot the existing sources separately, including BLE event temperatures by slot, and keep historical mixed rollups accurately labelled without exposing BLE identifiers.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The series API exposes independent thermostat MsgID 24, SAT tick room, and per-slot BLE temperature series; raw and per-minute rollup paths agree.
- [x] #2 The device graph labels each source clearly and only renders BLE slot lines when samples exist; no BLE MAC or unsupported human label is exposed.
- [x] #3 Pre-existing mixed room rollups are not labelled as one sensor source.
- [x] #4 Focused backend and browser tests prove source separation, missing BLE data, legacy rollups, labels, and plotted values; API docs describe the series.
- [x] #5 The versioned dashboard image is deployed using the current release procedure and its live version and health are verified.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Determine the exact series keys supported by the deployed 0.11.1 image and extend rollback stripping/tests to remove every unsupported key, including thermostatRoom, satRoom, satTarget and BLE slots. 2. Audit test_per_unit_numbers_are_exact so request data, aggregation and expected date share one captured injected clock; add a frozen 23:59:59-to-00:00:00 rollover regression. 3. Remove or re-anchor stale mutants and correct the sat-target browser-test target name. 4. Reproduce the map marker contrast failure as a single test and fix isolation/timing without increasing its timeout. 5. Run the full release-tree suite with PocketBase, the Docker test stage and six source mutants; rebuild and hash the source/image artifacts. Do not tag, merge, push or deploy; keep AC #5 open.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Raw window 2026-12-14: dashboard series.iter_samples writes thermostat OpenTherm MsgID 24 and SATTICK room= into the same room key; source changes can therefore look like jumps. Valid MsgID 24 samples are 18.49–19.50 C, SATTICK room= is 18.60–22.97 C. ID 24 is room temperature; ID 25 is boiler flow. Firmware EV_BLE carries slot, temperature, humidity, battery and RSSI; this capture has SATbleenable=false, roster count 0, and no BLE event records. Proposed labels: thermostat room (OpenTherm 24), SAT room input (SATTICK), and BLE sensor slot N (EV_BLE); retain old mixed rollups only as explicitly combined legacy data.

Implementation in dashboard worktree: split MsgID 24 and SATTICK room values, add per-slot EV_BLE arrays, preserve old mixed rollups as roomLegacy, and wire source-aware chart labels. Focused tests are pending the concurrent 0.11.1 suite/deploy.

2026-12-15: Post-version-bump check: python -B -m unittest tests.test_series_rollup.RollupEqualsRaw tests.test_frontend_sat_target tests.test_versioning — 27 tests pass. The broader focused command reached RollupJobAndService setup but could not start it because OTGW_PB_BIN is unset (PocketBase 0.40.6 required). The earlier post-rebase focused integration run recorded 36 tests passing before this version-only edit. Release and live verification remain pending.

Release approval for TASK-3443 v0.12.0 was requested by Discord DM; NAS remains unchanged pending Robert's explicit yes. Checked active peers: no agent is working on the dashboard app.

2026-12-15 RC preparation: added dashboard HANDOFF section 46 and plan section 6 to distinguish the already-deployed NAS baseline (last recorded 0.11.1, 6e0326d) from the untagged, undeployed 0.12.0 candidate. Added source-separation and label mutants; all six new mutants are RED. Strengthened the BLE slot regression assertion so a missing key fails as an assertion. Full release-tree suite is running with the official PocketBase 0.40.6 Windows AMD64 asset; its release archive digest matched upstream.

Agent check on 2026-12-15: agent://1092 is running in the OTGW-dashboard base worktree on TASK-3439 (last activity 1d4h); its latest status says it is waiting for this TASK-3443 RC report before integrating on master. This supersedes the earlier note that no agent was working on the dashboard. No integration or deployment has been performed.

2026-12-15 RC verification: release-tree unittest ran 519 tests in 716.717s and failed 3 tests/1 error: test_per_unit_numbers_are_exact expected date 2026-12-14 but got 2026-12-15; test_every_mutant_applies_to_the_current_tree found two pre-existing non-applying mutants; test_after_the_script_every_stored_row_holds_only_the_keys_of_the_old_image_and_the_chart_still_answers found new thermostatRoom/satRoom keys unsupported by the old rollback image; test_marker_count_text_has_4_5_to_1_contrast_per_state_and_every_marker_has_a_white_2px_ring_in_both_themes timed out waiting for map markers. Focused source tests: 27 PASS; all six new source mutants RED. Local Docker source-archive test stage: 17 PASS; run image build succeeded. Source archive SHA-256 e02150c018e744bb0d17427cff290171fcac03f4b378484eebceff1ee5e1d76a; image tar SHA-256 d50a869d77178dbc41ed0cff088cce32b2af0e8f33f50d8e600bd562db0cfaf7. Synthetic Playwright chart captured at dist/rc-0.12.0-828439b/chart-source-lines.png; legend/readout show thermostat MsgID 24, SATTICK input and BLE slot 3 separately. Tag v0.12.0 remains absent; no merge/push/deploy; AC #5 stays open pending explicit yes and live health check.

Coordinator remediation request received 2026-12-15: fix the 0.11.1 rollback key contract, date-sensitive assertion, stale mutants/target, and reproduce/fix the isolated map-marker test without raising timeout; then rerun full suite, Docker test stage and six new mutants, rebuild artifacts, and report. No tag, merge, push or deployment; AC #5 remains open.

Coordinator remediation follow-up: `tests.test_app.JobTests.test_per_unit_numbers_are_exact` rerun with OTGW_PB_BIN passed 1 test in 8.338s; the 2026-12-14/15 mismatch did not reproduce, and TODAY already derives from injected NOW, so no edit. Mutant definitions: removed the two non-applying legacy entries and corrected sat-target-drawn-over-the-others; tests.test_mutant_runner passed 4 tests and all six new source mutants were RED. Full suite remains pending after all fixes.

Map marker contrast test isolation: the named test passed alone before the adjustment (1 test, 8.039s) and after it (1 test, 5.487s). Navigation readiness changed from networkidle to domcontentloaded; the test still waits for #map .mdot with the same 60-second timeout. The isolated timeout did not reproduce; full-suite behavior remains pending.

Date-boundary follow-up: audited tests/test_app.py; NOW is captured once, TODAY and neighboring dates derive from it, and AppBase injects Clock(NOW) into client/guard/jobs/service and request timestamps. Added UtcDayBoundaryTests.test_injected_clock_and_record_days_roll_over_at_utc_midnight with frozen 2026-12-14 23:59:59 and 2026-12-15 00:00:00 clocks; it passed 1 test in 0.005s. JobTests.test_per_unit_numbers_are_exact with OTGW_PB_BIN passed 1 test in 9.849s. No production edit; full suite rerun remains pending.

Rollback compatibility verification: updated the source script/tests and HANDOFF/DEPLOY-0.10.0 instructions for the 0.11.1 key set. The real PocketBase test initially exposed a stale assertion expecting satTarget to be null in old-image rollups even though satTarget is a protected 0.11.1 key; removed that contradictory assertion while retaining before/after equality across every supported key. `OTGW_PB_BIN=... python -B -m unittest tests.test_strip_series_key` passed 8 tests in 6.850s. No live database accessed.

Final RC verification on commit 4118d97fb774a68d58c3c5130597a3e855171fed: full release-tree suite with PocketBase 0.40.6: 520 tests, 680.683s, OK. tests.test_strip_series_key: 8 tests OK; tests.test_mutant_runner: 4 tests OK, six new source mutants RED. Docker test stage from the archived source: 17 tests OK. Image runtime metadata: VERSION=0.12.0, BUILD=4118d97. Source tar dist/otgw-dashboard-4118d97.tar.gz SHA-256 e91da991d205ea1cb898698b3d815985ea94bc5b94534c9b9f816663754dc6ca. Image tar dist/rc-0.12.0-4118d97-final/img_4118d97.tar.gz SHA-256 505d0931e8beae583c31616d828b01069111ea3dca25e11ec74ccbf71525fa1b; layer-list SHA-256 c13f22de82864d8b0b1eaa26b70e351d97ecbd58bddab21b99e8742d142ffa06. ADR judge: exit 0, 0 violations, 0 enforcement ADRs matched. No release tag, merge, push, NAS change or deployment; AC #5 remains open.

Deployment handoff (2026-12-15): Robert requested deploying 0.12.0. Agent 1092 is the single rollout owner under the full authorization he reports and is holding for the final merged-tree suite to be green. Read-only NAS preflight at 06:31:31Z: DASH_TAG 6e0326d; API version 0.11.1/hash 6e0326d; dashboard running/healthy, restart count 0; /healthz ok, guard_on false, job_degraded false, job_fail_streak 0; /api/jobs running false, pending false, 26/26 runs OK in the prior 24h. Host load 2.08/2.25/2.66, /volume1 free 958 GB. No image load, .env edit, or container recreate was performed; deployment remains blocked by the coordinator hold until final-tree suite green.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed dashboard RC verification gaps: rollback cleanup now preserves the 0.11.1 key set (including satTarget) and removes unknown series keys; rollback docs updated; midnight rollover regression added; map test wait stabilized without raising its 60-second timeout; stale mutants and target expectation corrected. Checks: full suite 520 tests OK in 680.683s; PocketBase rollback tests 8/8; mutant runner 4/4 (six new source mutants RED); archived Docker test stage 17/17; image reports VERSION=0.12.0, BUILD=4118d97; ADR judge exit 0 with no violations. Commit 4118d97fb774a68d58c3c5130597a3e855171fed. Source archive SHA-256 e91da991d205ea1cb898698b3d815985ea94bc5b94534c9b9f816663754dc6ca; image tar SHA-256 505d0931e8beae583c31616d828b01069111ea3dca25e11ec74ccbf71525fa1b; layer-list SHA-256 c13f22de82864d8b0b1eaa26b70e351d97ecbd58bddab21b99e8742d142ffa06. No release tag, merge, push or deployment; AC #5 remains open pending explicit approval and live health verification.
<!-- SECTION:FINAL_SUMMARY:END -->

## Closure

Done 2026-12-15. 0.12.0 is live on the NAS: master and tag `v0.12.0` at `4118d97`, image config `sha256:3172c7bf...` (tar sha256 `505d0931...`), image-only deploy at 06:49:53Z; hooks unchanged. Final tree: 520 tests OK (third run; two earlier runs each had one flaky Playwright timeout, both green alone), strip tests 8 OK, mutant runner 4 OK plus six source mutants RED, Docker test stage 17 OK. Live: `/api/version` 0.12.0/4118d97, health ok with no degraded job/hot, tunnel headers still 403, start run ok 61 s / 2,876 batches, `/series?step=300` returns `thermostatRoom`, `satRoom` and `roomLegacy` separately. Not verified live: a BLE slot line (selected unit/window had no BLE sample). AC1-AC5 met.

---
id: TASK-3447
title: Conditional local recording fallback around remote telemetry
status: To Do
assignee: []
created_date: '2026-12-14T22:24:53Z'
updated_date: '2026-12-22T02:00:47Z'
labels:
  - telemetry
  - diagnostics
milestone: 2.1.0
dependencies:
  - TASK-2984
ordinal: 1374000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Remote telemetry remains PSRAM-only. On PSRAM units where telemetry is opted in, hide only the local diagnostic UI card; preserve all existing remote telemetry settings, consent, API, capture/upload behavior, and existing local-recorder API/state behavior. On PSRAM units opted out, local recording remains a fallback. On units without PSRAM, hide remote telemetry and keep local recording as the only in-product path, using the bounded 8 KiB heap ring only when the recorder, task stack, ring, and ADR-030 5,120 B reserve fit. Keep the existing diagnostic routes and OTGWMIX1 download contract.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Remote telemetry remains available only on PSRAM-capable boards; on boards without PSRAM its UI option stays hidden and the API refuses an ON request.
- [x] #2 On boards without PSRAM, local recording remains visible and start/stop/download work through /api/v2/diag/recording when the 8 KiB heap ring and recorder fit while preserving the ADR-030 5,120 B reserve; an insufficient-heap refusal allocates no ring.
- [x] #3 On PSRAM boards with remote telemetry opted out, local recording remains available as a fallback.
- [x] #4 The /api/v2/diag/recording routes and OTGWMIX1 download format remain available for the fallback; capture tooling and archived decoders remain compatible.
- [x] #5 Current API/C4/user documentation and live UI text describe the conditional behavior; historical release notes remain unchanged.
- [ ] #6 Focused host/browser tests and evaluate.py --quick pass; the per-task esp32-combo build and bench evidence for PSRAM-opted-in and no-PSRAM fallback are recorded before completion.
- [x] #7 On PSRAM boards with remote telemetry opted in, hide only the local diagnostic UI card; do not alter Remote Telemetry settings or behavior, stop an active local recording, clear DiagRecordingOn, change boot resume, or change the existing local-recording API behavior.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Revise the Proposed ADR-348 contract and related task wording to explicitly supersede only the no-PSRAM local-start refusal while preserving all current Remote Telemetry settings and runtime behavior; review before firmware implementation.
2. Restore the bounded 8 KiB no-PSRAM local ring behind a preflight for recorder buffers, task stack, ring, free heap, largest block, and the 5,120 B reserve; keep the no-PSRAM Remote Telemetry UI/API refusal unchanged.
3. On PSRAM, hide only the local diagnostic card when health reports telemetry opted in; leave the Remote Telemetry card, opt-in/consent state, upload/capture path, local recorder APIs, active state, persisted setting, and boot resume unchanged.
4. Update the focused tests, translations, and current API/C4/user documentation; do not rewrite historical release notes.
5. Run the focused host/browser checks and evaluate.py --quick, then coordinate the single esp32-combo build and bench checks for no-PSRAM fallback and PSRAM/telemetry compatibility.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-14: Robert clarified by DM: “De lokale route moet blijven, als remote telemetry er niet is. Alleen als remote telemetry ingeschakeld is, dan is lokaal debug diagnose niet nodig, en kan worden uitgeschakeld worden.” Follow-up DM asks whether “not there” means telemetry opted out on supported units or builds/boards without telemetry capability, because TASK-3350 records a no-PSRAM refusal.

2026-12-14: Sent consolidated scope and plan for approval to Robert by DM (message 1582162801525526552). Recommended option A preserves the current no-PSRAM unavailable behavior; option B would restore a standalone fallback and supersede TASK-3350. Awaiting his choice before implementation.

Current coverage mapped: tests/webui/diag-recording-controls.test.mjs exercises start/stop/download and no-PSRAM refusal; tests/test_rtel_nopsram_unavailable.py verifies the no-PSRAM hard refusal; tests/test_remote_telemetry_optin_state.py covers opt-in transitions. Extend these for conditional local-recording behavior rather than removing fallback coverage.

2026-12-14: Robert’s latest direct instruction selects the no-PSRAM local fallback: remote telemetry stays PSRAM-only/hidden without PSRAM, and local recording is the sole recording option there. This supersedes the earlier option-A recommendation and TASK-3350’s no-PSRAM recorder refusal. The updated plan is pending maintainer review before implementation.

2026-12-14 investigation: platformTaskCreatePinnedPsramStack falls back to an internal stack without PSRAM (platform_esp32.h:1252-1269); remoteTelemetryTask stores the ring before its SVC_OFF upload guard. The latent 8 KiB heap branch can therefore be reused only after a preflight that covers recorder buffers, task stack, ring, and the 5,120 B reserve. remoteTelemetryLocalStop frees the no-PSRAM ring, so its download window is while recording is active.

2026-12-14: Updated implementation plan sent to Robert by DM for approval (https://discord.com/channels/@me/1570160296146899116/1582166958592495769). Asked one decision: preserve the existing no-PSRAM ring-free-on-Stop behavior (recommended) or retain 8 KiB for download after Stop. No code changes until approval.

2026-12-14 planning evidence: tests/test_remote_telemetry_local_start_leak.py documents the .61 no-PSRAM max block as 31,732 B and models the shared recorder buffers (14,096 B) + task stack (10,240 B) + heap ring (8,192 B) as 32,528 B before the 5,120 B reserve. This is historical .61 evidence, not a current .76 measurement; the new fallback must use live preflight/bench evidence and reduce its footprint if the budget does not fit.

2026-12-14: Robert instructed the work to continue. Proceeding with the conservative existing no-PSRAM lifecycle: Stop releases the heap ring, and the download is available only while capture is active. The 5,120 B reserve remains mandatory; the 8 KiB ring is not assumed to fit without preflight and bench evidence.

Implementation resumed under the approved TASK-3447 contract: no-PSRAM local fallback uses the bounded 8 KiB heap ring only after the recorder, task stack, ring, and 5,120 B reserve preflight; Stop frees the no-PSRAM ring; telemetry opt-in disables local recording on PSRAM units.

2026-12-15: Robert requires strict backward compatibility for existing Remote Telemetry users: no changes to Remote Telemetry settings or behavior. Revised scope is to hide only the local diagnostic UI card when telemetry is opted in; do not stop/clear local recording, change boot resume, or alter existing recorder API behavior on PSRAM. No firmware implementation has been applied; test/ADR drafts are being aligned with this constraint before review.

2026-12-15 clarification: No, remote telemetry remains PSRAM-only. The proposed 8 KiB no-PSRAM heap ring is local-only and does not create TLS connections or upload records.

2026-12-15: Revised Proposed ADR-348 for the backward-compatibility constraint: on opted-in PSRAM units, hide only the local diagnostic UI card; do not change Remote Telemetry settings/runtime or local-recorder API/state/boot-resume behavior. The no-PSRAM 8 KiB ring remains local-only behind the full heap preflight. Firmware implementation is waiting for plan approval.

2026-12-15: Sent Robert the revised compatibility plan for explicit approval by Discord DM before firmware implementation (https://discord.com/channels/@me/1570160296146899116/1582179543022829590). Implementation remains paused pending his reply.

2026-12-15, interactive, 00:38 CET: Robert approved the revised plan (submitted choice: approve). Proceed within the confirmed Remote Telemetry compatibility boundaries.

2026-12-15: After interactive approval, focused host baseline tests were run before firmware edits. The no-PSRAM start/preflight cases fail on the current code (refused as DIAG_REFUSED_NO_PSRAM); PSRAM start and no-PSRAM remote-telemetry 409 behavior pass. Existing browser tests cover no-PSRAM local controls and the opted-in PSRAM card visibility.

2026-12-15: Implemented the bounded no-PSRAM heap preflight and post-core recheck; PSRAM startup path remains unchanged. The local card is hidden only when health reports PSRAM plus telemetry opt-in; the hidden card does not call or mutate the recorder API. Current API, C4, guide, FAQ and README text now describe local-only no-PSRAM capture and the retained OTGWMIX1 routes.

2026-12-15 verification: test_remote_telemetry_local_start_leak.py (6 tests), test_rtel_nopsram_unavailable.py (4), test_local_recording_one_recorder.py (4), test_diag_decode.py (9), the diagnostic recording browser tests (4), remote telemetry browser tests (11), and the targeted OptInState.test_c3_switching_off_keeps_the_consent test passed. The full test_remote_telemetry_optin_state.py command timed out after 180 seconds while running later mutation checks; its first 15 tests passed, including the consent-preservation case. python evaluate.py --quick passed with 107 checks, 0 failures, 0 warnings, and a 100% health score. The esp32-combo build and bench evidence remain open under AC #6.

2026-12-17 otgw-dev, HOLDER NOTE (coordinator order). The code of this task is NOT on origin/dev. Two commits hold it: 80a2971b3 (TASK-3447: preserve conditional local recording fallback, 81 files incl. ADR-348 Proposed, api/openapi.yaml, c4 docs, remote-telemetry guide) and e1332ff1f (TASK-3447: record build and bench status). Robert parked the conditional local recording fallback to 2.1.0 on 16 Dec. Do not delete the last holder: both commits are reachable from the main tree local dev branch and from lane/task-3036-r, lane/sat-tests, lane/sat-minstart-2, lane/poc-2905, lane/fuzz-2976, lane/deadcode, docs/rtcard-hidden and bak/task-3036-r-pre-3449-20261215, and the worktree wt-3447-b is detached on 80a2971b3. Before removing any of these, check with: git branch --contains 80a2971b3 and git merge-base --is-ancestor 80a2971b3 origin/dev (must stay false until the work lands). A named holder branch holder/task-3447 (worktree wt-3447-b) was created on 2026-12-17 for exactly this. Also untracked in wt-3447-b and NOT committed anywhere: tests/test_diag_recording_nopsram_preflight.py, do not remove that worktree before this file is judged. lane/sat-verdict, which also carried the two commits, was deleted on 2026-12-17 after the supersession check for TASK-3311; the commits are still held by the branches above.

2026-12-22: this task file existed only in a local lane and is brought to dev unchanged by the agentic setup review (TASK-3684), so that it cannot get lost and its number stays taken. The code and evidence are still on the local branch holder/task-3447; the status above is the one of that lane and was not checked against dev.

2026-12-22, status checked against dev and set to To Do, milestone 2.1.0. No commit of this task is on origin/dev. Decision of 2026-12-16 in OTGW-field-data/_comms/plan_inprogress_cleanup_2026-12-16.md: keep it parked, it returns in one design pass with the lite capture, which Robert wants, when that is picked up for 2.1.0. The ticked criteria were proven on the lane build of 2026-12-15, not on dev: prove them again after the rebase. Holder: holder/task-3447 (tip 3d7d1ba72), which also holds tests/test_diag_recording_nopsram_preflight.py; that file is no longer only in a worktree. The worktree wt-3447-b was removed on 2026-12-22, the branch stays.
<!-- SECTION:NOTES:END -->

---
id: TASK-3980
title: 'Dashboard: fleet map full screen with a clear minimize button (and Esc)'
status: Done
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-30T19:29:00Z'
updated_date: '2026-12-31T10:42:38Z'
field_updated_at:
  status: '2026-12-31T10:42:38.817Z'
  assignee: '2026-12-30T23:41:04.845Z'
  content: '2026-12-31T10:42:38.817Z'
labels:
  - dashboard
  - webui
  - ux
milestone: 2.1.0
dependencies: []
references:
  - TASK-3957
priority: medium
workflow_history:
  - at: '2026-12-30T23:41:04Z'
    from: To Do
    status: In Progress
  - at: '2026-12-31T01:32:01Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-31T06:51:13Z'
    checked: {ac: [3]}
  - at: '2026-12-31T10:42:38Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's request 2026-12-30 (screenshot fleet map): the map view in the dashboard must open full screen with a button (the small 'enlarge' arrow); in that full-screen view there must be a clear minimize/back-to-dashboard button (and Esc works). Keep zoom/centre/markers/legend and the existing back link; responsive desktop/mobile; no new external services; tests and before/after screenshots. Not in the 2.0.2 firmware release; handle after the 2.0.2 critical chain, at the dashboard release (Q11/Q15) or separately with Robert's yes. Owner Claude-dashboard-builder with Claude-ux-designer. Cross-ref TASK-3957.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The fleet map opens full screen from the small enlarge button and closes with a clear minimize/back-to-dashboard button and Esc.
- [x] #2 Zoom, centre, markers, legend and the existing back link are kept; responsive desktop/mobile; no new external services.
- [x] #3 Tests and before/after screenshots; same dashboard release as TASK-3957 if that is still open, else separate with Robert's yes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 19:34 Q17 = A (Robert): TASK-3980 (map full screen + minimize/back button) goes into the planned dashboard release when it is green/tested/reviewed; same release as the counting line and TASK-3957; publication after green/review. Built and tested after the 2.0.2 firmware priority.

2026-12-30 19:34 (Robert, clarification): Q17/TASK-3980 is only for the DASHBOARD backend/frontend (OTGW-dashboard: map full screen + back button), NOT for the firmware and not for 2.0.2/2.0.3 firmware. Q17=A applies only to the dashboard release; no firmware change and no firmware release item. This firmware-backlog task is administration only.

2026-12-31 00:41 Claude-dashboard-builder: picked up. OTGW-dashboard lane/claude-map-fullscreen on 9dff48d, built, NOT committed. A layer over the page with a button that is always visible (Full screen / Back to dashboard), and the full screen of the browser where it exists; Esc closes an open card first.
- Written: 12 tests and 10 mutants. Only the light checks ran: node --test tests/test_mapzoom.js 7 of 7.
- Not run yet: all Chrome tests and mutants. No screenshots yet. All ACs stay open.
- Waits for free memory: a test may start below 78 % commit charge, it was 84 % at 00:36. Every step runs one at a time.

2026-12-31 00:45 review requested at OMP-reviewer (e456387, after a repeat). No landing/deploy yet.

2026-12-31 00:47 correction: e456387 belongs to TASK-3963/3974, not 3980. TASK-3980 has NO SHA yet; it follows after the running repeat + mutant proof.

2026-12-31 01:27 OMP-reviewer APPROVE on fb03146 (minor fix -> new SHA; wait for the new SHA).

2026-12-31: lane/claude-map-fullscreen fb03146 + 9c38608, both APPROVED by OMP-reviewer. New tests red on 9dff48d (11 of 12, 1 skipped), OK now; neighbouring map tests 61 of 61 OK on fb03146, 34 OK and 1 skipped on 9c38608; mutants 14 of 14 red on fb03146 and the 2 of the card position red on 9c38608. Pictures: OTGW-field-data/_comms/ux/task3980 (synthetic data). Not checked: real phone, iPhone, Safari, Firefox, screen reader. Release 0.15.0 prepared locally: release commit d0e9609 (merge of all approved lanes), deploy sheet and scripts 7b8eea2, lane/claude-release-next. NOT live. Open: full suite on d0e9609, deploy tests, Robert's morning go.

2026-12-31 01:36 OMP-reviewer verdict dashboard-release 0.15.0 (d0e9609 + 7b8eea2 + e49b155): APPROVE on the merge, deploy docs and scripts. Nit in deploy0150.sh: masking sed -E 's/[0-9A-Fa-f]{8,}/<id>/g' does not mask gateway ids (10 chars a-z2-7); mask [a-z0-9]{10} too or print the count only; grep 'error' matches innocent text (false-positive CHECK NOT CLEAN) - not a blocker, to be taken in the same edit. test_step1.py needs OTGW_PB_BIN/MemAvailable and could not finish at the reviewer -> run in the test slot with the PocketBase binary; test_deploy0150.py OK. Full suite on the merge + test_step1 in the test slot. No deploy/migration/fill without Robert's morning go (Q32 + go).

2026-12-31 05:42 Q32 = A (Robert his own answer, DM 1588069364924686421, 06:40 local, reply to 1587996237582438400): the line 'X more registered before 2.0.2 and are not counted' on the registered-gateways tile may go into the dashboard release. Rule commit c899ffa stays; review was APPROVE.

2026-12-31 07:48 release tests of dashboard 0.15.0 all green on lane/claude-release-next f93ae0a (image commit d0e9609): full suite 739 tests OK, 3 skipped (two screenshot tests without OTGW_SHOTS, one test of file rights that cannot run on Windows); deploy/0150/test_step1.py with PocketBase 0.43.1 21 checks ok; test_deploy0150.py 13 checks ok. Numbers in docs/DEPLOY-0.15.0.md, commit 5826d3b. Nothing pushed, nothing live. Not checked: the NAS itself, a real phone, Safari, Firefox, screen reader. Open: Robert's go for the PocketBase step, the dashboard image and the fill. AC3: tests and pictures before/after are there (_comms/ux/task3980), same release as TASK-3957.

Live since 31 December 2026 08:51 in dashboard 0.15.0 (image d0e9609, OTGW-dashboard lane/claude-release-next 7a683f7, not pushed yet). Robert's yes: Q36 and Q37 in his own direct messages, 08:08 to 08:11. Counts and times: docs/DEPLOY-0.15.0.md. Looked at live in Chrome at 1280 and 375 wide: full screen, back with the button and with Escape. Not checked: a real phone, Safari, Firefox, a screen reader. Status Done after the push.

Dashboard 0.15.0 is on GitHub: master of OTGW-dashboard = 7a683f7 (fast-forward from 9dff48d, seen with git ls-remote on 2026-12-31 after 11:40). Robert's yes: Q40, Discord message 1588135249177485426. The image with this work (d0e9609) has been live since 2026-12-31 08:51.
<!-- SECTION:NOTES:END -->

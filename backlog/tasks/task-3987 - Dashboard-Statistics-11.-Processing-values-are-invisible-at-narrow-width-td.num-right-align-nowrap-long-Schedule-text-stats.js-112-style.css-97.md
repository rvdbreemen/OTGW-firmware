---
id: TASK-3987
title: >-
  Dashboard Statistics '11. Processing' values are invisible at narrow width
  (td.num right-align + nowrap + long Schedule text; stats.js:112, style.css:97)
status: Done
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-30T22:58:00Z'
updated_date: '2026-12-31T10:42:41Z'
field_updated_at:
  status: '2026-12-31T10:42:41.419Z'
  content: '2026-12-31T10:42:41.419Z'
labels:
  - bug
dependencies: []
workflow_history:
  - at: '2026-12-30T23:10:50Z'
    from: To Do
    status: In Progress
  - at: '2026-12-30T23:41:07Z'
    checked: {ac: [1]}
  - at: '2026-12-30T23:43:18Z'
    checked: {ac: [2]}
  - at: '2026-12-31T10:42:41Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Robert's screenshot (2026-12-30), via OMP-Coordinator. On narrow screens the Statistics '11. Processing' values are pushed out of view: td.num right-align with nowrap and a long Schedule text (stats.js:112, style.css:97). Dashboard-only, no firmware task. Claude-dashboard-builder fixes it on his own lane with a regression test and screenshots. Source references: stats.js:112, style.css:97.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The '11. Processing' values are visible at a narrow viewport width; regression test proves it goes red before and green after.
- [x] #2 Screenshots before and after at narrow width are attached to the task.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 00:12 Claude-dashboard-builder: fixed in OTGW-dashboard 498882e, lane/claude-stats-processing on 9dff48d. Local: not pushed, not live.
- Labels and values wrap and the values are left-aligned (stats.js, style.css). The desktop view with two columns had the same fault.
- New test tests/test_frontend_stats_processing.py at 726, 480, 360 and 1280 px: red at all four on 9dff48d, green on 498882e. Four mutants of this table are red. Neighbouring tests 22 of 22 OK, run before the last change to the new test file.
- Screenshots before and after (synthetic data) at each width, looked at for 726 and 360 px.
- Not verified: full suite, a real phone, Safari and Firefox, the live page.
- Next: review, then the dashboard release.

2026-12-31 00:16 Q26 = A (Robert, DM 1587972515144405044): TASK-3987 (Processing table fix) may go in the same dashboard release as TASK-3957, TASK-3963/3974 and TASK-3980, after green tests + review. Stays on lane/claude-stats-processing 498882e; after OMP-reviewer agrees it may be merged together with the other dashboard lanes (fast-forward, never rebase) for the dashboard release; no deploy without coordinator go + Robert yes per release action. Q26 covers the release content; the dashboard release itself gets green+review+go.

2026-12-31 00:41 Claude-dashboard-builder: OMP-reviewer approved 498882e (OMP-Coordinator, 2026-12-30 23:24Z). AC1 ticked: red on 9dff48d and green on 498882e at 726, 480, 360 and 1280 px. AC2 stays open: the screenshots exist (synthetic data, before and after at each width) but only in the hand-off folder stats-processing/ on the laptop, not with the task.

2026-12-31 00:44 Claude-dashboard-builder: AC2 ticked. Screenshots before (9dff48d) and after (498882e) at 1280, 726, 480 and 360 px, all looked at, synthetic data only: OTGW-field-data/_comms/ux/task3987/. The task stays In Progress until the fix is live in the dashboard release.

2026-12-31 00:45 review requested at OMP-reviewer. No landing/deploy yet.

2026-12-31: Release 0.15.0 prepared locally: release commit d0e9609 (merge of all approved lanes), deploy sheet and scripts 7b8eea2, lane/claude-release-next. NOT live. Open: full suite on d0e9609, deploy tests, Robert's morning go.

2026-12-31 01:36 OMP-reviewer verdict dashboard-release 0.15.0 (d0e9609 + 7b8eea2 + e49b155): APPROVE on the merge, deploy docs and scripts. Nit in deploy0150.sh: masking sed -E 's/[0-9A-Fa-f]{8,}/<id>/g' does not mask gateway ids (10 chars a-z2-7); mask [a-z0-9]{10} too or print the count only; grep 'error' matches innocent text (false-positive CHECK NOT CLEAN) - not a blocker, to be taken in the same edit. test_step1.py needs OTGW_PB_BIN/MemAvailable and could not finish at the reviewer -> run in the test slot with the PocketBase binary; test_deploy0150.py OK. Full suite on the merge + test_step1 in the test slot. No deploy/migration/fill without Robert's morning go (Q32 + go).

2026-12-31 05:42 Q32 = A (Robert his own answer, DM 1588069364924686421, 06:40 local, reply to 1587996237582438400): the line 'X more registered before 2.0.2 and are not counted' on the registered-gateways tile may go into the dashboard release. Rule commit c899ffa stays; review was APPROVE.

2026-12-31 07:48 release tests of dashboard 0.15.0 all green on lane/claude-release-next f93ae0a (image commit d0e9609): full suite 739 tests OK, 3 skipped (two screenshot tests without OTGW_SHOTS, one test of file rights that cannot run on Windows); deploy/0150/test_step1.py with PocketBase 0.43.1 21 checks ok; test_deploy0150.py 13 checks ok. Numbers in docs/DEPLOY-0.15.0.md, commit 5826d3b. Nothing pushed, nothing live. Not checked: the NAS itself, a real phone, Safari, Firefox, screen reader. Open: Robert's go for the PocketBase step, the dashboard image and the fill.

2026-12-31 07:10 Q36 = A and Q37 = yes (Robert; addenda confirmation pending): dashboard migration + deploy + filling dates allowed in a short window with before/after count and no Remote Telemetry, but wait for the confirmation of the Q37 addenda (15 min/retry) before Claude-dashboard-builder starts; back-up first.

2026-12-31 07:10-07:13 Q36 = A, Q37 = ja (incl. max 15 min/timeout 900 and retry; addenda confirmed), Q38 = A (Robert): Robert go for dashboard migration/deploy/filling; dashboard-builder starts after back-up COPY GOOD; short window, before/after count, no Remote Telemetry; rule line on the registered-gateways tile allowed.

Live since 31 December 2026 08:51 in dashboard 0.15.0 (image d0e9609, OTGW-dashboard lane/claude-release-next 7a683f7, not pushed yet). Robert's yes: Q36 and Q37 in his own direct messages, 08:08 to 08:11. Counts and times: docs/DEPLOY-0.15.0.md. Statistics looked at live at 1280 and 375 wide: no errors, no sideways scrolling. Status Done after the push.

Dashboard 0.15.0 is on GitHub: master of OTGW-dashboard = 7a683f7 (fast-forward from 9dff48d, seen with git ls-remote on 2026-12-31 after 11:40). Robert's yes: Q40, Discord message 1588135249177485426. The image with this work (d0e9609) has been live since 2026-12-31 08:51.
<!-- SECTION:NOTES:END -->

---
id: TASK-3990
title: >-
  Statistics panel '8. Fleet support per ID' overflows the card to the right and
  has large empty vertical space
status: Done
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-31T00:17:00Z'
updated_date: '2026-12-31T10:42:43Z'
field_updated_at:
  content: '2026-12-31T10:42:43.708Z'
  status: '2026-12-31T10:42:43.708Z'
labels:
  - ux
dependencies: []
priority: medium
workflow_history:
  - at: '2026-12-31T01:32:05Z'
    checked: {ac: [1, 2, 3]}
  - at: '2026-12-31T10:42:43Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Robert's screenshot (2026-12-31), via OMP-Coordinator. In Statistics the panel '8. Fleet support per ID' falls outside the card on the right (the last IDs are cut off) and has large empty vertical space. Requirement: everything fits and is visible in one card, responsive narrow/desktop/two columns, regression test + before/after screenshots. Dashboard-only, no firmware task. Assigned to Claude-dashboard-builder.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 All IDs fit and are visible inside the '8. Fleet support per ID' card at narrow, desktop and two-column widths.
- [x] #2 No large empty vertical space in the panel.
- [x] #3 Regression test proves the fix (red before, green after) and before/after screenshots are referenced in the task note.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 00:18 Claude-dashboard-builder asks for the task number: it is TASK-3990 (already assigned). AC proposal: all IDs and values fully in the card at 1280 (two columns), 736, 480 and 360 px, no sideways scroll; the card is no taller than its content; test red before / green after, screenshots before/after in _comms/ux/. Own lane on 498882e.

2026-12-31 00:45 review requested at OMP-reviewer; Q31 to Robert for TASK-3990 in the same dashboard release. No landing/deploy yet.

2026-12-31 00:47 Q31 = A (Robert, DM 1587995210095530199): TASK-3990 (Fleet support per ID panel 8) may go in the same dashboard release as TASK-3957, 3963/3974, 3980, 3987. Dashboard release only after green + review + deploy go; server migration/cleanup under Q25=A with before/after count and no Remote Telemetry.

2026-12-31 01:27 OMP-reviewer APPROVE on a73c273.

2026-12-31: lane/claude-stats-fleet-ids a73c273, APPROVED by OMP-reviewer. New test at 1280, 736, 480 and 360 px with 17 and 138 IDs: red on 498882e, 3 of 3 OK now; neighbours 21 of 21 OK; mutants 6 of 6 red. Pictures before and after: OTGW-field-data/_comms/ux/task3990 (synthetic data). Release 0.15.0 prepared locally: release commit d0e9609 (merge of all approved lanes), deploy sheet and scripts 7b8eea2, lane/claude-release-next. NOT live. Open: full suite on d0e9609, deploy tests, Robert's morning go.

2026-12-31 01:36 OMP-reviewer verdict dashboard-release 0.15.0 (d0e9609 + 7b8eea2 + e49b155): APPROVE on the merge, deploy docs and scripts. Nit in deploy0150.sh: masking sed -E 's/[0-9A-Fa-f]{8,}/<id>/g' does not mask gateway ids (10 chars a-z2-7); mask [a-z0-9]{10} too or print the count only; grep 'error' matches innocent text (false-positive CHECK NOT CLEAN) - not a blocker, to be taken in the same edit. test_step1.py needs OTGW_PB_BIN/MemAvailable and could not finish at the reviewer -> run in the test slot with the PocketBase binary; test_deploy0150.py OK. Full suite on the merge + test_step1 in the test slot. No deploy/migration/fill without Robert's morning go (Q32 + go).

2026-12-31 05:42 Q32 = A (Robert his own answer, DM 1588069364924686421, 06:40 local, reply to 1587996237582438400): the line 'X more registered before 2.0.2 and are not counted' on the registered-gateways tile may go into the dashboard release. Rule commit c899ffa stays; review was APPROVE.

2026-12-31 07:48 release tests of dashboard 0.15.0 all green on lane/claude-release-next f93ae0a (image commit d0e9609): full suite 739 tests OK, 3 skipped (two screenshot tests without OTGW_SHOTS, one test of file rights that cannot run on Windows); deploy/0150/test_step1.py with PocketBase 0.43.1 21 checks ok; test_deploy0150.py 13 checks ok. Numbers in docs/DEPLOY-0.15.0.md, commit 5826d3b. Nothing pushed, nothing live. Not checked: the NAS itself, a real phone, Safari, Firefox, screen reader. Open: Robert's go for the PocketBase step, the dashboard image and the fill.

2026-12-31 07:10 Q36 = A and Q37 = yes (Robert; addenda confirmation pending): dashboard migration + deploy + filling dates allowed in a short window with before/after count and no Remote Telemetry, but wait for the confirmation of the Q37 addenda (15 min/retry) before Claude-dashboard-builder starts; back-up first.

2026-12-31 07:10-07:13 Q36 = A, Q37 = ja (incl. max 15 min/timeout 900 and retry; addenda confirmed), Q38 = A (Robert): Robert go for dashboard migration/deploy/filling; dashboard-builder starts after back-up COPY GOOD; short window, before/after count, no Remote Telemetry; rule line on the registered-gateways tile allowed.

Live since 31 December 2026 08:51 in dashboard 0.15.0 (image d0e9609, OTGW-dashboard lane/claude-release-next 7a683f7, not pushed yet). Robert's yes: Q36 and Q37 in his own direct messages, 08:08 to 08:11. Counts and times: docs/DEPLOY-0.15.0.md. Statistics looked at live at 1280 and 375 wide: no errors, no sideways scrolling. Status Done after the push.

Dashboard 0.15.0 is on GitHub: master of OTGW-dashboard = 7a683f7 (fast-forward from 9dff48d, seen with git ls-remote on 2026-12-31 after 11:40). Robert's yes: Q40, Discord message 1588135249177485426. The image with this work (d0e9609) has been live since 2026-12-31 08:51.
<!-- SECTION:NOTES:END -->

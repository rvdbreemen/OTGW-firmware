---
id: TASK-3974
title: >-
  Backfill registration dates for all pre-2.0.2 registrations: registration date
  from existing record, deletion date 2027-02-01
status: Done
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-30T16:29:00Z'
updated_date: '2026-12-31T10:42:36Z'
field_updated_at:
  status: '2026-12-31T10:42:36.491Z'
  assignee: '2026-12-30T23:41:01.265Z'
  content: '2026-12-31T10:42:36.491Z'
labels:
  - tooling
  - registration
milestone: m-4
dependencies: []
priority: medium
workflow_history:
  - at: '2026-12-30T23:41:01Z'
    from: To Do
    status: In Progress
  - at: '2026-12-31T08:38:16Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-31T10:42:36Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
One-time backfill related to TASK-3963 (Robert 2026-12-30 16:29): for every pre-2.0.2 registration record without dates, fill the registration date (the existing record created/first-seen date; if absent the best fitting existing date) and the deletion date = 2027-02-01. Run once the fields exist; Remote Telemetry stays outside. Owner Claude-dashboard-builder.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every pre-2.0.2 registration record without dates has a registration date (existing created/first-seen, else the best fitting existing date) and deletion date 2027-02-01; Remote Telemetry rows are untouched.
- [x] #2 The backfill is an idempotent one-time script with a test and a count report; runs with coordinator/Robert check on counts.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:31 (ADR-437): the firmware version in the record decides the date, not the missing dates alone: pre-2.0.2 (betas included) -> registration date = existing created/first-seen (or backend now), deletion date 2027-02-01; 2.0.2 and later -> registration date = now, deletion date = now + 24 months. Test both cases, plus a 2.0.1 row sent after the release.

2026-12-30 17:23 Q6 = A: ADR-437 56c2dbb88 Accepted with links in ADR-401 and ADR-431; old pre-2.0.2 rows are replaced on a clean re-registration; the yes on the counts at fill-in is also the yes for automatic deletion on 2 February 2027 without a copy.

2026-12-30 18:43 Robert Q10=A/Q11=A (DM 1587903615111008337): migration + daily cleanup + dashboard release after green; Remote Telemetry stays outside.

2026-12-30 22:55 Q25 = A (Robert, DM 1587967144509833379): his yes is for the RULE, not for fixed numbers. Every gateway that registers again on 2.0.2 replaces its old rows; old pre-2.0.2 rows get removal date 2027-02-01; daily cleanup; Remote Telemetry is always excluded. No new count question per action. Current state 59 old rows / 25 gateways / 2 of 2.0.2 is context, not a new question.

2026-12-31 00:41 Claude-dashboard-builder: picked up. Built in the same commits as TASK-3963 (OTGW-dashboard e456387 + 2594721): scripts/registrations_backfill_expires.py only looks by default, refuses when the counts differ from the ones given, and can be undone until 1 February 2027.
- Read-only count 2026-12-30 22:48Z: 59 old rows of 25 gateways, 2 rows of 2.0.2. The fill has not run; both ACs stay open.
- No mutants on this script yet. Review still to do.

2026-12-31 00:45 review requested at OMP-reviewer (2594721). No landing/deploy yet.

2026-12-31 00:47 correction: review requested on lane/claude-registrations-legacy range 9dff48d..2594721 (contains e456387 + 2594721).

2026-12-31 01:27 OMP-reviewer APPROVE on range 9dff48d..2594721 (nit 8a5c91b); Q32 c899ffa is a separate commit.

2026-12-31: the one-time fill is scripts/registrations_backfill_expires.py (look, fill, undo; refuses other numbers than the ones given), header note on undo in 8a5c91b, APPROVED by OMP-reviewer; no mutants on this script. Not run on the server. Count of 30 December: 59 older rows of 25 gateways; it is counted again right before the fill (Q25). Release 0.15.0 prepared locally: release commit d0e9609 (merge of all approved lanes), deploy sheet and scripts 7b8eea2, lane/claude-release-next. NOT live. Open: full suite on d0e9609, deploy tests, Robert's morning go.

2026-12-31 01:36 OMP-reviewer verdict dashboard-release 0.15.0 (d0e9609 + 7b8eea2 + e49b155): APPROVE on the merge, deploy docs and scripts. Nit in deploy0150.sh: masking sed -E 's/[0-9A-Fa-f]{8,}/<id>/g' does not mask gateway ids (10 chars a-z2-7); mask [a-z0-9]{10} too or print the count only; grep 'error' matches innocent text (false-positive CHECK NOT CLEAN) - not a blocker, to be taken in the same edit. test_step1.py needs OTGW_PB_BIN/MemAvailable and could not finish at the reviewer -> run in the test slot with the PocketBase binary; test_deploy0150.py OK. Full suite on the merge + test_step1 in the test slot. No deploy/migration/fill without Robert's morning go (Q32 + go).

2026-12-31 05:42 Q32 = A (Robert his own answer, DM 1588069364924686421, 06:40 local, reply to 1587996237582438400): the line 'X more registered before 2.0.2 and are not counted' on the registered-gateways tile may go into the dashboard release. Rule commit c899ffa stays; review was APPROVE.

2026-12-31 07:48 release tests of dashboard 0.15.0 all green on lane/claude-release-next f93ae0a (image commit d0e9609): full suite 739 tests OK, 3 skipped (two screenshot tests without OTGW_SHOTS, one test of file rights that cannot run on Windows); deploy/0150/test_step1.py with PocketBase 0.43.1 21 checks ok; test_deploy0150.py 13 checks ok. Numbers in docs/DEPLOY-0.15.0.md, commit 5826d3b. Nothing pushed, nothing live. Not checked: the NAS itself, a real phone, Safari, Firefox, screen reader. Open: Robert's go for the PocketBase step, the dashboard image and the fill.

Live since 31 December 2026 08:51 in dashboard 0.15.0 (image d0e9609, OTGW-dashboard lane/claude-release-next 7a683f7, not pushed yet). Robert's yes: Q36 and Q37 in his own direct messages, 08:08 to 08:11. Counts and times: docs/DEPLOY-0.15.0.md. Fill at 09:36: DONE, 66 rows (59 old of 25 gateways, 7 new), 0 rows without a date afterwards; the script refuses other numbers than the ones just counted. Registration date = the existing created. Telemetry not changed: 22 devices before and after.

Dashboard 0.15.0 is on GitHub: master of OTGW-dashboard = 7a683f7 (fast-forward from 9dff48d, seen with git ls-remote on 2026-12-31 after 11:40). Robert's yes: Q40, Discord message 1588135249177485426. The image with this work (d0e9609) has been live since 2026-12-31 08:51.
<!-- SECTION:NOTES:END -->

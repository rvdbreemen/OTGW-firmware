---
id: TASK-3957
title: >-
  Dashboard: chart fixes (1 h view control setpoint with flame on; PWM value 0
  is not continuous)
status: Done
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-30T13:41:00Z'
updated_date: '2026-12-31T11:07:00Z'
labels:
  - dashboard
  - tooling
dependencies: []
priority: medium
field_updated_at:
  status: '2026-12-31T10:42:33.826Z'
  assignee: '2026-12-30T23:40:54.542Z'
  content: '2026-12-31T10:42:33.827Z'
workflow_history:
  - at: '2026-12-30T23:40:54Z'
    from: To Do
    status: In Progress
  - at: '2026-12-31T01:31:55Z'
    checked: {ac: [2]}
  - at: '2026-12-31T10:42:33Z'
    from: In Progress
    status: Done
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Claude-dashboard-builder's lane/claude-chart-fixes (wt-claude-dash-charts, 3961d39): on the device page draw the control setpoint in the 1 h view, only with the flame on; a PWM value of 0 is not 'continuous'. 18/18 mutants red, frontend modules retested per module. Tooling/dashboard lane, not firmware 2.0.2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The chart fixes lane (lane/claude-chart-fixes, 3961d39) is reviewed and pushed to dev.
- [x] #2 The chart fix tests pass per module.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:27 pushed to OTGW-dashboard origin/master as 9dff48d (eec8a4d..9dff48d, chart fixes 3961d39 + merge of backup lane). Tests: backup+mutants 16 rc0 (1 skipped on Windows), control setpoint/chart gaps/daily report 26 rc0. Nothing live changed: live stays 0.14.3; a separate release with Robert's yes.

2026-12-30 16:31 Robert answered interactively 'Q3: C' on the dashboard testunit IDs: do nothing; 1341b21 is NOT pushed; the full testunit IDs stay in docs/DEPLOY-0.14.3.md and in the history; no history rewrite. If the repository is ever made public, sanitize the history first.

30 dec 2026: geland op OTGW-dashboard origin/master, eec8a4d (backup) en 9dff48d (grafieken + merge). Niet live; live blijft 0.14.3. Nacontrole vond 4 volledige IDs van eigen testunits in docs/DEPLOY-0.14.3.md (commit 77de0ce). Besluit Robert (Q3: C): laten staan, ook in de geschiedenis, niet herschrijven. Wordt de repo ooit openbaar, dan eerst de geschiedenis saneren.

2026-12-31 00:41 Claude-dashboard-builder: picked up, the second round of fixes from the review. OTGW-dashboard lane/claude-chart-fixes on 9dff48d, built, NOT committed.
- AC1 is met only for the first round (9dff48d is on origin/master). Both ACs stay open for the second round.
- Not run yet: the six Chrome modules, test_daily_field_report and 9 mutants. OMP-reviewer approves if these are green.
- Waits for free memory: a test may start below 78 % commit charge, it was 84 % at 00:36. Every step runs one at a time.

2026-12-31 00:45 review requested at OMP-reviewer (027c5ec). No landing/deploy yet.

2026-12-31 00:47 confirmation: TASK-3957 = 027c5ec on 9dff48d, review requested.

2026-12-31 01:27 OMP-reviewer APPROVE on 027c5ec.

2026-12-31: lane/claude-chart-fixes 027c5ec, APPROVED by OMP-reviewer. 57 of 57 tests OK per module, new tests red on 9dff48d (2 of 3; the third guards behaviour that was right), mutants 9 of 9 red. AC1 stays open: reviewed, not pushed. Release 0.15.0 prepared locally: release commit d0e9609 (merge of all approved lanes), deploy sheet and scripts 7b8eea2, lane/claude-release-next. NOT live. Open: full suite on d0e9609, deploy tests, Robert's morning go.

2026-12-31 01:36 OMP-reviewer verdict dashboard-release 0.15.0 (d0e9609 + 7b8eea2 + e49b155): APPROVE on the merge, deploy docs and scripts. Nit in deploy0150.sh: masking sed -E 's/[0-9A-Fa-f]{8,}/<id>/g' does not mask gateway ids (10 chars a-z2-7); mask [a-z0-9]{10} too or print the count only; grep 'error' matches innocent text (false-positive CHECK NOT CLEAN) - not a blocker, to be taken in the same edit. test_step1.py needs OTGW_PB_BIN/MemAvailable and could not finish at the reviewer -> run in the test slot with the PocketBase binary; test_deploy0150.py OK. Full suite on the merge + test_step1 in the test slot. No deploy/migration/fill without Robert's morning go (Q32 + go).

2026-12-31 05:42 Q32 = A (Robert his own answer, DM 1588069364924686421, 06:40 local, reply to 1587996237582438400): the line 'X more registered before 2.0.2 and are not counted' on the registered-gateways tile may go into the dashboard release. Rule commit c899ffa stays; review was APPROVE.

2026-12-31 07:48 release tests of dashboard 0.15.0 all green on lane/claude-release-next f93ae0a (image commit d0e9609): full suite 739 tests OK, 3 skipped (two screenshot tests without OTGW_SHOTS, one test of file rights that cannot run on Windows); deploy/0150/test_step1.py with PocketBase 0.43.1 21 checks ok; test_deploy0150.py 13 checks ok. Numbers in docs/DEPLOY-0.15.0.md, commit 5826d3b. Nothing pushed, nothing live. Not checked: the NAS itself, a real phone, Safari, Firefox, screen reader. Open: Robert's go for the PocketBase step, the dashboard image and the fill.

Live since 31 December 2026 08:51 in dashboard 0.15.0 (image d0e9609, OTGW-dashboard lane/claude-release-next 7a683f7, not pushed yet). Robert's yes: Q36 and Q37 in his own direct messages, 08:08 to 08:11. Counts and times: docs/DEPLOY-0.15.0.md. AC1 stays open until the push to GitHub; that needs Robert's yes.

Dashboard 0.15.0 is on GitHub: master of OTGW-dashboard = 7a683f7 (fast-forward from 9dff48d, seen with git ls-remote on 2026-12-31 after 11:40). Robert's yes: Q40, Discord message 1588135249177485426. The image with this work (d0e9609) has been live since 2026-12-31 08:51. AC1: 3961d39 is an ancestor of that master; the repository has no dev branch, master is its shared branch.

2026-12-31 11:06 push evidence: dashboard master 7a683f7 pushed (FF on 9dff48d); 3961d39 and 498882e are in it.
<!-- SECTION:NOTES:END -->

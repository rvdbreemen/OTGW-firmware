---
id: TASK-3265
title: >-
  Telemetry dashboard: de-register a unit (purge all its data and block it, keep
  a tombstone) and a separate remove-tombstone action
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T21:12:00Z'
updated_date: '2026-12-17T08:06:22Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1250000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-04 21:37 (typed, relayed by the coordinator): 'For the dashboard, add a de-registering option. I should be able to select a unit, and then just delete the whole unit and ALL it's data that was stored for that unit.' Robert chose option B on 2026-12-04 (DM 1578518686527000698, 21:09 UTC, answer to the coordinator's DM 1578515289686020149): DE-REGISTER = purge ALL data of the unit AND block it; keep only a tombstone devices row with blocked=true (uploads refused 503/403, the gateway backs off to 15 min per ADR-317) plus the two audit rows (uid and times only, no data). A SECOND explicit action 'remove tombstone' deletes the devices row; the UI warns that the unit re-enrols at its next login if the gateway still uploads. Today delete-all only deletes the batches rows and keeps devices, dash_unit_stats (incl. approximate lat/lon), dash_decode_cache until the next hourly job, per-unit parts of dash_aggregates until the next run (pocketbase/pb_hooks/otgw_dash_routes.pb.js:77-89, app/dashboard/service.py:257-263). Repo D:/Users/Robert/Documents/GitHub/RvdB/OTGW-dashboard, worktree wt-dash-task. Fixed requirements: purge dash_unit_stats and the unit's separable aggregates in the SAME action, not at the next job; per-collection counts BEFORE and AFTER (all 0) shown on screen; one ordered purge, a failure leaves a clear partial report and a retry, never a silent half state; audit rows stay and the UI says so; typed confirm = unit id; no secret header (LAN, no login by Robert's choice); tombstone rows visibly marked 'de-registered, blocked' on the Units and Controls screens. No pre-delete backup exists and the Hyper Backup schedule of the NAS is unverified: say so in the dialog and in the docs. Plan to the coordinator before coding; deploy only in the coordinator slot with the guard disarm rule (dash_guard.armed false before any stop or rollback). Synthetic units only; never delete a real unit's data.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Plan (options, recommendation) sent to the coordinator before any code
- [ ] #2 De-register purges batches, dash_unit_stats, dash_decode_cache, the unit's watermark and its separable dash_aggregates in one ordered action, sets the tombstone (blocked) and reports per-collection counts before and after; a forced failure midway gives a partial report and a retry that completes it; tests red on the old delete-all, green on the fix (synthetic units)
- [ ] #3 Remove-tombstone deletes the devices row only after a de-register, with the re-enrolment warning; typed confirm = unit id on both actions; audit rows kept; tombstones shown as de-registered, blocked on Units and Controls; screenshots with synthetic data
- [ ] #4 Deployed through the runbook in the coordinator slot with the guard disarm rule; docs/api.md and the HANDOFF updated (incl. no pre-delete backup)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for a recorded plan: the task Implementation Notes (task file lines 34-36 at origin/dev) hold only the 2026-12-05 milestone move; git grep in OTGW-field-data for TASK-3265 finds only _comms/dashboard_deploy_package_b5dfc37_2026-12-05.md (a deploy package, not a plan) and a task-file copy under _comms/cleandev_check. No plan message, DM id or plan section was found. Risk that stays: Process only: the design choice (one all-or-nothing transaction instead of the ordered purge with partial report the AC asked for) was never put to the coordinator or Robert as options, so that deviation from the fixed requirements was not approved on record. Proposed follow-up: none || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Purge, tombstone and before/after counts are covered: OTGW-dashboard master tests/test_pb_deregister.py:39-57 (before counts, after all 0 except the tombstone marker, devices blocked, upload 403, other unit untouched; wm:<uid> watermark seeded at :20 and gone at :50). Red/green recorded in commit 736afcf message: "tests/test_pb_deregister.py: 6 tests on a real PocketBase 0.40.6; red on the old hooks (4 failures, 1 error), green now." But the forced-failure clause is not met as written: the implementation is one transaction that rolls everything back (service.py deregister docstring: "One PocketBase transaction: it ends complete or not at all"), and the only failure test, test_pb_deregister.p Risk that stays: The AC's partial-report-and-retry path is unevidenced; the real behaviour is all-or-nothing, which is tested. Also commit 736afcf says it deletes "every dash_aggregates row" (test seeds per-unit aggregate rows and expects 0 after), so whether fleet aggregates of other units are dropped until the next job run is not settled by the test and was not checked here. Proposed follow-up: none || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Code and tests cover most of it: remove-tombstone refused (409) before a de-register and when no longer blocked, test_pb_deregister.py:74-75 and :85-91; audit rows kept, :80; re-enrolment warning text in frontend/assets/controls.js:47 ("If the unit still uploads, it registers again as a new unit and is accepted."); typed confirm typeId: dev.id on both dialogs, controls.js:35 and :46, and server-side need_confirm in service.py deregister and remove_tombstone; tombstone pill and Controls page in tests/test_frontend_deregister.py (test_units_list_shows_the_tombstone_pill_only_for_the_tombstone, test_tombstone_controls_page_offers_only_remove_tombstone), commit fd6e275 records "5 tests green; re Risk that stays: No visual evidence of the dialogs and tombstone marking; a layout or wording problem on the real Units/Controls pages would go unseen. Label wording differs slightly from the AC text. Proposed follow-up: none || AC4 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Deploy: docs/VERSIONS.md row 0.6.0 (b5dfc37) lists "de-register and tombstone (migration 05)" and "Live since 2026-12-06 20:38"; the package _comms/dashboard_deploy_package_b5dfc37_2026-12-05.md:8 and :31 includes the de-register routes and a guard-disarm read step, but no execution record of that deploy (runbook steps, guard check result) was found; HANDOFF has sections for the v0.7.0 and v0.7.1 deploys only (sections 20, 21). docs/api.md: git grep for deregister, remove-tombstone and deregister-preview on master finds no route documentation, only 'deregistered units' at docs/api.md:63. HANDOFF mentions de-register only in passing (lines 306, 321); no section documents the de-register actio Risk that stays: docs/api.md does not describe deregister, deregister-preview and remove-tombstone, so an API user or agent has no contract for them; the 'no pre-delete backup, Hyper Backup schedule unverified' warning required in the docs is absent; whether the guard-disarm rule was applied during the 20:38 deploy is not on record. Proposed follow-up: none

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: AC1 (plan), AC2 (partial-report and retry clause not met, the implementation is all-or-nothing), AC3 (partly) and AC4 (deploy inferred, docs unverified) are unticked, no waiver in Robert's words (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).

Superseded (Robert, interactive 09:06): "TASK-3263, TASK-3265, TASK-3266, TASK-3271 en TASK-3434 blijven Done omdat de dashboard-release 0.10.1 ze vervangt; wat daar niet bewezen is, laat ik vallen." Drafted by the coordinator, adopted by Robert as his own via the option 'Ja, zin is van mij'. Closed 2026-12-14 as superseded or landed in 0.10.1 (commit 0d14fe627). Open ACs stay unticked: AC1 AC2 AC3 AC4. Evidence lives in the dashboard repo (docs/EVIDENCE-0.9.9-stats-window.md, HANDOFF.md section 15, VERSIONS.md); not re-verified today. Status stays Done, no AC ticked. Risk that stays: the open ACs are dropped without per-AC proof.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: commits and test files opened; I: deployment Commits: 736afcf, 34e25b2, fd6e275, 38a264c. Reason: De-register and tombstone routes, service and frontend are on dashboard master (736afcf, 34e25b2, fd6e275), merged in 38a264c, in the deployed image lineage; tests test_pb_deregister.py and test_frontend_deregister.py exist. Deployment is inferred (HANDOFF 306 says hooks needed first; v0.7.0 had no PB diff vs b5dfc37). Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->

## Closure

Closed 2026-12-14: landed and live. Deregister and remove-tombstone routes, UI action and audits exist (`otgw_dash_routes.pb.js`, `controls.js`, `server.py`).

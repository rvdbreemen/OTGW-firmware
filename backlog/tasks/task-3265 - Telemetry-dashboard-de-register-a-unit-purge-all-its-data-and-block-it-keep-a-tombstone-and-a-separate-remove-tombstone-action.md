---
id: TASK-3265
title: >-
  Telemetry dashboard: de-register a unit (purge all its data and block it, keep
  a tombstone) and a separate remove-tombstone action
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T21:12:00Z'
updated_date: '2026-12-06T22:25:44Z'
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
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: commits and test files opened; I: deployment Commits: 736afcf, 34e25b2, fd6e275, 38a264c. Reason: De-register and tombstone routes, service and frontend are on dashboard master (736afcf, 34e25b2, fd6e275), merged in 38a264c, in the deployed image lineage; tests test_pb_deregister.py and test_frontend_deregister.py exist. Deployment is inferred (HANDOFF 306 says hooks needed first; v0.7.0 had no PB diff vs b5dfc37). Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->

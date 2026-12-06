---
id: TASK-3263
title: 'Telemetry dashboard: show the firmware version in the Units list'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T20:56:00Z'
updated_date: '2026-12-06T22:25:35Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1249000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-04 21:25 (typed, relayed by the coordinator): wants the firmware version in the Unit screen of the remote telemetry dashboard. The device page already shows it (frontend/assets/device.js:16), the home card and the stats page too; the Units list (units.html, units.js) has no firmware column. Data path exists: GET /api/units carries fw per unit, frontend/assets/api.js:63 maps it. Frontend-only change in the OTGW-dashboard repo (D:/Users/Robert/Documents/GitHub/RvdB/OTGW-dashboard, worktree wt-dash-task); no PocketBase, API or firmware change; no ADR-302 change (fw is already collected). Deploy only in the coordinator slot.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The Units list shows a Firmware column from the existing fw field; an unknown or empty fw shows a plain placeholder
- [ ] #2 A long or odd string is safe: 2.0.0-beta.545+abc1234 (04-12-2026) and a 1.x string such as 1.7.11+abcdef0 render without breaking the table layout or the sort; the value is HTML-escaped
- [ ] #3 Screenshots from scripts/dev_preview.py with synthetic data, before and after, including the long string; the dashboard unit tests pass (tests.test_unit tests.test_pb_gate tests.test_app) and a frontend check covers the new column
- [ ] #4 Deployed on the NAS through the runbook in the coordinator slot, and the live Units list shows the firmware (no data other than fw touched)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: git log in OTGW-dashboard, tests/test_frontend_units_fw.py, HANDOFF d37794d deploy (b5dfc37 rollback image contains 38a264c) Commits: 2757e78, cea71ff, 38a264c. Reason: Firmware column on dashboard master (2757e78, cea71ff), merged in 38a264c, which is an ancestor of the deployed b5dfc37/v0.7.0 image; test_frontend_units_fw.py exists. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->

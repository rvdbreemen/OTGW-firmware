---
id: TASK-3263
title: 'Telemetry dashboard: show the firmware version in the Units list'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T20:56:00Z'
updated_date: '2026-12-17T08:06:14Z'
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
- [x] #1 The Units list shows a Firmware column from the existing fw field; an unknown or empty fw shows a plain placeholder
- [x] #2 A long or odd string is safe: 2.0.0-beta.545+abc1234 (04-12-2026) and a 1.x string such as 1.7.11+abcdef0 render without breaking the table layout or the sort; the value is HTML-escaped
- [ ] #3 Screenshots from scripts/dev_preview.py with synthetic data, before and after, including the long string; the dashboard unit tests pass (tests.test_unit tests.test_pb_gate tests.test_app) and a frontend check covers the new column
- [ ] #4 Deployed on the NAS through the runbook in the coordinator slot, and the live Units list shows the firmware (no data other than fw touched)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): OTGW-dashboard master: frontend/units.html:16 has <th scope="col">Firmware</th>; frontend/assets/units.js:17 renders '<td class="fwc" title="' + A.esc(u.fw || '') + '">' + (u.fw ? A.esc(u.fw) : '<span class="muted">unknown</span>') + '</td>'. Test tests/test_frontend_units_fw.py (at 2757e78, lines 57-72) asserts the column at index 2, values for synthunit1/2 and 'unknown' for empty fw. Recorded run, commit 2757e78 message: "Test: tests/test_frontend_units_fw.py (Chrome through Playwright, synthetic units; red on the old frontend, green with the column)." Later full-suite run, commit 79bf1dc message: "full suite 197 OK, node 7 pass." || AC2 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): units.js:17 on master escapes fw with A.esc in both cell text and title; CSS .fwc (2757e78, widened to 13rem in cea71ff) cuts with ellipsis. tests/test_frontend_units_fw.py at 2757e78: FW map includes '1.7.11+abcdef0', a long beta string with date in parentheses, and '<b>x</b> & "q"'; asserts markup is text (line 69), 9 cells per row (line 71), cell width < 300 px and ellipsis at 1280 and 390 px (lines 76-86). Recorded result: commit 2757e78 "red on the old frontend, green with the column"; commit 79bf1dc "full suite 197 OK". Sort: grep for 'sort' in master frontend/assets/units.js returns nothing, the Units table has no sort, so that clause has nothing to break. || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Frontend check exists (tests/test_frontend_units_fw.py, commit 2757e78) and a later full-suite line exists (79bf1dc: "full suite 197 OK"). Looked for TASK-3263 before/after screenshots: git ls-tree of OTGW-dashboard master design/screenshots-frontend has avg-*, tables-*, units-real-* shots from other changes but none named for the Firmware column or TASK-3263; no hit for 3263 in OTGW-field-data comms or bench-nas. No recorded run of tests.test_unit tests.test_pb_gate tests.test_app tied to the 2757e78/cea71ff commits was found (the commit message records only the new frontend test). Risk that stays: No visual before/after record of the column with the long string at the time of the change; a layout regression visible only to the eye (column clipping, wrap) would not have been caught by the record, only by the 300 px width assertion. Later Units layout changes (0.7.2, 0.7.3) were measured separately. Proposed follow-up: none || AC4 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Deploy of an image containing the column is recorded: OTGW-dashboard master docs/VERSIONS.md:13 "| 0.6.0 | b5dfc37 | 2026-12-05 | ... Firmware column ... Live since 2026-12-06 20:38 |"; 38a264c (merge with the column) is in that release. docs/HANDOFF.md:342-343 (v0.7.0 deploy) records checks of health, /api/version, footer and "/api/units 4 units all active" but no line that the live Units list shows the Firmware column. No live screenshot or live check of the column found. Risk that stays: The live page was never recorded showing fw values; a live data issue (fw empty for real units, so every row shows 'unknown') would go unnoticed. Also, the 0.6.0 deploy carried migrations 00/04/05 and hook changes, so the clause 'no data other than fw touched' does not hold for that deploy as a whole; it was bundled with other work. Proposed follow-up: none

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: AC3 (before/after screenshots, three dashboard test modules run) and AC4 (live Units list shows fw) are unticked; code and column test exist on dashboard master (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).

Superseded (Robert, interactive 09:06): "TASK-3263, TASK-3265, TASK-3266, TASK-3271 en TASK-3434 blijven Done omdat de dashboard-release 0.10.1 ze vervangt; wat daar niet bewezen is, laat ik vallen." Drafted by the coordinator, adopted by Robert as his own via the option 'Ja, zin is van mij'. Closed 2026-12-14 as superseded or landed in 0.10.1 (commit 0d14fe627). Open ACs stay unticked: AC3 AC4. Evidence lives in the dashboard repo (docs/EVIDENCE-0.9.9-stats-window.md, HANDOFF.md section 15, VERSIONS.md); not re-verified today. Status stays Done, no AC ticked. Risk that stays: the open ACs are dropped without per-AC proof.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: git log in OTGW-dashboard, tests/test_frontend_units_fw.py, HANDOFF d37794d deploy (b5dfc37 rollback image contains 38a264c) Commits: 2757e78, cea71ff, 38a264c. Reason: Firmware column on dashboard master (2757e78, cea71ff), merged in 38a264c, which is an ancestor of the deployed b5dfc37/v0.7.0 image; test_frontend_units_fw.py exists. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->

## Closure

Closed 2026-12-14: landed in dashboard 0.10.1. The Units list has the firmware column (`frontend/assets/units.js`, `.fwc`); the live `/assets/units.js` contains it.

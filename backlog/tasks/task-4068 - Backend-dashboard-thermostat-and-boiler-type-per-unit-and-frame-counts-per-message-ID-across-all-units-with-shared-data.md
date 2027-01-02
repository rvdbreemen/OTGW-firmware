---
id: TASK-4068
title: >-
  Backend dashboard: boiler and thermostat per unit, from the maker codes in
  message IDs 2 and 3
status: In Progress
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-02T13:09:00Z'
updated_date: '2027-01-02T19:21:56Z'
field_updated_at:
  content: '2027-01-02T19:21:56.774Z'
labels:
  - dashboard
milestone: 2.1.0
dependencies: []
priority: medium
workflow_history:
  - at: '2027-01-02T14:49:43Z'
    checked: {ac: [1, 2, 3]}
  - at: '2027-01-02T14:53:37Z'
    checked: {ac: [4]}
  - at: '2027-01-02T19:21:56Z'
    checked: {ac: [3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 13:15 (Robert in #core-otgw-talk 1588905106122739885; 1588905452639363227 was a caption): thermostat and boiler (maker) type per unit from MsgID 2/3 (Member-ID list) in the shared data. Scope narrowed: the part 'frame counts per message ID across all units' is out, because map 6 'Frames per message ID' already exists. First step read-only check of the shared data; then design/implementation and an answer to Robert. Owner @claude-dashboard-builder; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Units, the page of a unit and panel 7 of Statistics name the boiler and the thermostat, 'not reported' when nothing came in
- [x] #2 A model is named only when maker code and product code together match one known product
- [x] #3 Live on the NAS, with the run duration measured before and after
- [x] #4 Codes in day rows of an older version are read back in small steps; a deleted code is in no stored row after the next run
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 13:15 scope change (OMP-Coordinator): only thermostat and boiler (maker) type per unit from ID 2/3 Member-ID list; frame counts per MsgID removed because map 6 'Frames per message ID' already exists (Robert's message 1588905452639363227 was a caption).

2027-01-02 15:49 built on OTGW-dashboard lane/claude-unit-types, 3705112 (0f8e841 plus fixes); not merged, not live. Evidence: full suite 838 tests OK, 3 skipped (0f8e841 was red: 9 failures in 5 page tests, causes fixed); 22 mutants red; a test through a real PocketBase covers keep, show and read back. Local field data, last day kept per unit, 22 units: boiler code at 17, thermostat code at 13, one model at 4. Not verified: run duration on the NAS. AC4 waits for the 24-hour measurement of 0.17.0 and Robert's own yes. IDs 93/94 are TASK-4069.

2027-01-02 15:54 now b05dcd4 (test-only commit on 3705112; the full suite ran on 3705112, the new tests and 24 mutants after it). Delete-all, deregister and delete-day through a real PocketBase leave no code in day rows or aggregates. Known small window: a deregister by the unit itself, exactly between the re-read and the write of one day row, can put that row back until the next run removes it; the normal write path has the same window, and a delete from the dashboard waits for the job. The code of 0.17.0 reads and extends the new day rows without an error, so a rollback is possible. Skipped tests: file rights on Windows (1) and screenshots without OTGW_SHOTS (2).

2027-01-02 15:55 merged to OTGW-dashboard master, b05dcd4 (GO of OMP-Coordinator 15:54), not live. Agreed difference from the design: on Units the boiler and the thermostat stand under the firmware version, because a column of their own does not fit 1280 px with real version strings.

2027-01-02 19:10 Robert DM 1588982959078248579: 'Is het ook mogelijk om de thermostaat te herkennen?' Can the thermostat also be recognised? (in the 93/94/95 plan; waits for Robert's GO).

2027-01-02 19:26 Robert DM 1588986768068448538: dashboard rollout can be done now; no 24-hour measurement has to be waited for (entry 752).

2027-01-02 19:26: Robert gave the explicit order to roll the dashboard out now (DM 1588986768068448538; entry 752). Builder runs 0.18.0 on the NAS; master pushed to 6ee5ea3.

Dashboard 0.18.0 (image 9b75d56) is live on the NAS since 2027-01-02 19:40. Run duration, first 34 minutes: 6 job runs, none failed: 115, 175, 115, 109, 113 and 91 s. 0.17.0 took mostly 45 to 90 s that afternoon, so the runs are longer now; why is not measured, reading older data back is the likely part. At 20:14, of 24 units: boiler 16 known, 6 being read back, 2 none; thermostat 11, 4 and 9. Source: docs/DEPLOY-0.18.0.md in OTGW-dashboard, commit d6fd529, tag v0.18.0, both pushed on 2027-01-02.

Criterion 3 ticked: 0.18.0 is live and the run duration is measured before (0.17.0, mostly 45 to 90 s) and after (91 to 175 s over 6 runs). OMP-Coordinator agreed on 2027-01-02 at 20:18.
<!-- SECTION:NOTES:END -->

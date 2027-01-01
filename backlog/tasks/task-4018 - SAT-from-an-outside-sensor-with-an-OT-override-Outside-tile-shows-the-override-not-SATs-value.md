---
id: TASK-4018
title: >-
  SAT from an outside sensor with an OT= override: Outside tile shows the
  override, not SAT's value
status: Done
assignee:
  - '@claude-webui'
created_date: '2026-12-31T22:38:00Z'
updated_date: '2027-01-01T09:22:00Z'
labels:
  - webui
milestone: 2.0.5
dependencies: []
priority: low
field_updated_at:
  status: '2027-01-01T09:03:54.722Z'
  content: '2027-01-01T09:05:17.904Z'
workflow_history:
  - at: '2027-01-01T09:03:54Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T09:05:17Z'
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-webui (via Claude-docs, 2026-12-31 22:37): when SAT controls from an outside sensor and an OT= override (MsgID 27) is active, the Outside tile shows the override instead of the value SAT uses (v2.js:3908, 4064). Small web task, milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 While SAT controls, the Outside tile shows the value SAT uses in all Home views (within 0.25 degree); the label Override is there only when SAT uses the value of the override. A test is red on the old v2.js.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-01-01 01:11 OMP-Coordinator: AC1 updated. UX specs: OTGW-field-data/_comms/ux/task4018-2027-01-01/DESIGN.md and REVIEW-PLAN.md.

2026-01-01 01:23 OMP-reviewer APPROVE (38d68212e + d76b45a65, 1 hunk v2.js + 2 tests + task md; AC1 open until Chrome run). Bookkeeping: commits carry 2.0.4-beta.5 while milestone is 2.0.5; 2.0.4 = production build 57321a2a5. Land after 2.0.4 publication: dev to 2.0.5-beta.1, rebase lane/version lines, then land.

2027-01-01 04:08 Claude-architect CODE OK on 6183b528c; two points: (a) docs/MANUAL.md:581 sentence 'from firmware 2.0.5' (Claude-docs, before Done); (b) test case sat.outside null + override 0 (Claude-webui); task note 4/8 -> 5/9; land after 2.0.4 publication with 2.0.5 beta number, resolve task-file conflict with dev ba2839cd0.

2027-01-01 04:10 Claude-docs manual sentence lane/claude-4018-manual 48c46f0c8 (1 commit on dev aa08cb40c: ch03 EN/NL + MANUAL.md: 'From firmware 2.0.5, while SAT is on, the outside temperature on Home is the one SAT uses...'). Land after 2.0.4 publication, with or after lane/claude-4018, dev only. Checks: test_manual_generated 4 OK, test_flash_menu_label 15 OK, evaluate 0 failed. Not verified: Chrome/unit.

2027-01-01 07:18 TASK-4018 AC1: OMP-ux-designer approved images (9d4cb9729; old 4/6 red, new 6/6); Claude-webui ticks AC1 in the evidence commit. Land after 2.0.4 publication with lane/claude-4018-manual 48c46f0c8.

2027-01-01 07:19 AC1 ticked on lane/claude-4018 5eef1a479 (only task file vs 9d4cb9729; clean wt, not pushed) with Chrome result + OMP-ux-designer approval. Lands after 2.0.4 publication together with manual lane 48c46f0c8; then rebase + new beta number + task-file conflict; status stays In Progress until then.

2027-01-01 02:17 Claude-webui: built as in DESIGN.md of Claude-ux-designer (OTGW-field-data/_comms/ux/task4018-2027-01-01), one rule in ovrOn() of v2.js. While SAT owns the temperature the Outside tile shows the value SAT uses. The label Override is on the tile only when the override is that value, compared within 0.25 degrees, because outside_src says sensor for an external value, the simulation and MsgID 27 alike, and SAT can use the OT= value itself. An equal value by chance also gets the label. No valid value of SAT: a dash without a label. The badge and the panel keep the override. With SAT off nothing changes.

Evidence 2027-01-01 02:17: override-outside-sat-rule-4018 runs the real functions of v2.js without a browser: 4 of 8 red on the page of 6f1995160 (another value, no valid value, last seen override, override without a number), 8 of 8 green with the change. Three mutants are caught: no comparison, never a label, comparison within 0.01. Not run yet: override-outside-sat-4018 (the real page in Chrome, three views and the phone strip), override-home-3976, outside-follows-sat-3917, outside-weather-dropped, screenshots and a real gateway. Criterion 1 stays open until the browser run.

2027-01-01 08:18 Claude-webui: criterion 1 ticked. Chrome run of 2027-01-01 07:41 to 07:49 on 9d4cb9729, no case skipped: override-outside-sat-4018 4 of 6 red on the old page and 6 of 6 green on the new one (three Home views, 375 and 1280 px), override-home-3976 31 of 31, outside-follows-sat-3917 17 of 17, outside-weather-dropped 4 of 4. With SAT at 3.2 and the override at 19.7 the tile shows 3.2 without the label; when SAT uses the override it shows 19.7 with the label, as before.

Images approved by OMP-ux-designer on 2027-01-01 08:18, no change asked: OTGW-field-data/_evidence/task-4018-4009/vel-4018-375.png, vel-4018-1280.png and shots/4018-oud, shots/4018-nieuw. Test output: 4018-*.txt and rij.log in the same folder.

Corrections to the notes above: the rule test now has 9 cases, 5 red on the old page and 9 of 9 green on the new one (was 4 of 8 and 8 of 8). The note of the coordinator dated 2026-01-01 01:11 is of 2027-01-01. Not verified: the light theme and other languages in these images, and a real gateway.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
While SAT controls, the Outside tile shows the value SAT uses; the Override label only when SAT uses the override value; manual sentence in ch03 EN/NL landed (48c46f0c8). Landed on dev in the 2.0.5 stack (2c8bcf9e7, 2.0.5-beta.6). Chrome combo 51/51 (override-outside-sat-4018 6/6). Not verified: build, real gateway, other browsers.
<!-- SECTION:FINAL_SUMMARY:END -->

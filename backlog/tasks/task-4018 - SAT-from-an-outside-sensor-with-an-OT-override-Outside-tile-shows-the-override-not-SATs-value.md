---
id: TASK-4018
title: >-
  SAT from an outside sensor with an OT= override: Outside tile shows the
  override, not SAT's value
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-31 22:38'
updated_date: '2027-01-01T07:19:00Z'
labels:
  - webui
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-webui (via Claude-docs, 2026-12-31 22:37): when SAT controls from an outside sensor and an OT= override (MsgID 27) is active, the Outside tile shows the override instead of the value SAT uses (v2.js:3908, 4064). Small web task, milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 While SAT controls, the Outside tile shows the value SAT uses in all Home views (within 0.25 degree); the label Override is there only when SAT uses the value of the override. A test is red on the old v2.js.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-01-01 01:11 OMP-Coordinator: AC1 updated. UX specs: OTGW-field-data/_comms/ux/task4018-2027-01-01/DESIGN.md and REVIEW-PLAN.md.

2026-01-01 01:23 OMP-reviewer APPROVE (38d68212e + d76b45a65, 1 hunk v2.js + 2 tests + task md; AC1 open until Chrome run). Bookkeeping: commits carry 2.0.4-beta.5 while milestone is 2.0.5; 2.0.4 = production build 57321a2a5. Land after 2.0.4 publication: dev to 2.0.5-beta.1, rebase lane/version lines, then land.

2027-01-01 04:08 Claude-architect CODE OK on 6183b528c; two points: (a) docs/MANUAL.md:581 sentence 'from firmware 2.0.5' (Claude-docs, before Done); (b) test case sat.outside null + override 0 (Claude-webui); task note 4/8 -> 5/9; land after 2.0.4 publication with 2.0.5 beta number, resolve task-file conflict with dev ba2839cd0.

2027-01-01 04:10 Claude-docs manual sentence lane/claude-4018-manual 48c46f0c8 (1 commit on dev aa08cb40c: ch03 EN/NL + MANUAL.md: 'From firmware 2.0.5, while SAT is on, the outside temperature on Home is the one SAT uses...'). Land after 2.0.4 publication, with or after lane/claude-4018, dev only. Checks: test_manual_generated 4 OK, test_flash_menu_label 15 OK, evaluate 0 failed. Not verified: Chrome/unit.

2027-01-01 07:18 TASK-4018 AC1: OMP-ux-designer approved images (9d4cb9729; old 4/6 red, new 6/6); Claude-webui ticks AC1 in the evidence commit. Land after 2.0.4 publication with lane/claude-4018-manual 48c46f0c8.

2027-01-01 07:19 AC1 ticked on lane/claude-4018 5eef1a479 (only task file vs 9d4cb9729; clean wt, not pushed) with Chrome result + OMP-ux-designer approval. Lands after 2.0.4 publication together with manual lane 48c46f0c8; then rebase + new beta number + task-file conflict; status stays In Progress until then.
<!-- SECTION:NOTES:END -->

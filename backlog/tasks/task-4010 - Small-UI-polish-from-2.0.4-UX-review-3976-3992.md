---
id: TASK-4010
title: Small UI polish from 2.0.4 UX review (3976/3992)
status: Done
assignee:
  - '@claude-ux-designer'
created_date: '2026-12-31T19:32:00Z'
updated_date: '2027-01-01T12:04:00Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: low
field_updated_at:
  content: '2027-01-01T09:27:16.178Z'
workflow_history:
  - at: '2027-01-01T09:03:16Z'
    checked: {ac: [2]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-ux-designer2 review 2026-12-31 19:24 (not blocking 2.0.4): deltaT shown at an overridden Flow; '35.00 %' next to '40%'; English names in the German override panel. Milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 At a glance, German, 375 px and 320 px, with the override badge shown: the status dot stays round and the badge moves to its own line when it does not fit next to the status text. Evidence: before and after screenshots.
- [x] #2 In the override panel and in Monitor > Statistics a temperature has one decimal (60.0°), as on Home; MsgID 58 keeps two; a test is red on the old v2.js.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fourth point (OMP-ux-designer, from OTGW-field-data/_comms/ux/task3992-panel-plaats-2026-12-31): At a glance at 375 px in German: next to the override badge the status text 'Kein Kessel verbunden' wraps and the status dot is squashed into an oval. Delta-T is calculated from the measured Flow and Return in three views: v2.js:4087 (System view), 4185 (At a glance), 4236 (Mission control), read at 338c5289f. The fix covers all three.

Scope split by OMP-Coordinator 2026-12-31: AC1 first asked for all three review points; delta-T (TASK-4009), the percent format (TASK-4013) and the English names (TASK-4014) are NOT fixed in this task. Delta-T is handled in TASK-4009 (label only, the calculation stays measured), not in this task.

2026-12-31 22:14 UX SPEC: OTGW-field-data/_comms/ux/task4009-4010-2026-12-31/SPEC.md. Scope after split: TASK-4010 = CSS At a glance 375 px (status dot flex:none, badge own line) + °C formatting (60.00 °C -> 60.0°, except MsgID 58; build Claude-webui); TASK-4013 = percentages 35%/35.5% (ready); TASK-4014 = German names via Monitor > Values (ready, MsgID 25 = Flow/Vorlauf); TASK-4009 = delta-T 'measured' (2.1.0, labels on drawing from 720 px).

2026-12-31 22:19 Claude-webui 2.0.5 stack lane/claude-4010-temp 1a52eb7c6 on dev 679fa4753: 428b08ff7 (TASK-4013 percent), 865cc074e (TASK-4014 names; MsgID 25 Flow/Vorlauf), 1a52eb7c6 (TASK-4010 AC2 temperature 60.0 deg, MsgID 58 two decimals). Not pushed; lands after 2.0.4 publication: this stack first, then UX2's AC1 (CSS) in lane/claude-4010; task file 4010 and version lines will conflict, keep both notes. Tests red on old -> 12/12 green; 4006 5/5, OT-log 18/18, evaluate 0 failed; Chrome/images not yet.

AC1: lane/claude-4010 bba76211e. .g-status in v2.css: flex:none on the dot, flex-wrap, the text stays beside the dot. Layout test for German at 375 and 320 px in tests/webui/override-home-3976.test.mjs. Not run yet: no red run, no green run, no screenshots; evaluate not run. Lands after Claude-webui's 2.0.5 stack; task file (not in her commit) and version lines go together.

2027-01-01 07:29 Claude-webui lane/claude-4010-temp b6a7c9556 (testfix 60.0 deg, German images 2/2, override-home-3976 31/31), local not pushed; Chrome slot now to Claude-ux-designer2 for TASK-4010 AC1 bba76211e (red/green run + images 375/320 + evaluate). Landing after 2.0.4: 4010 AC1 before/together with 4009.

2027-01-01 07:39 Claude-ux-designer2 AC1 result on lane/claude-4010 bba76211e: old CSS 31 green 2 red (375 px 'Kein Kessel verbunden' wraps 2 lines, 320 px dot 7x10 px); new 33/33 green; evaluate 117/0 FAIL/1 warning (w5500 header guard). Evidence: _evidence/task-4010-ac1/voor-na-4010-ac1.png + voor/ na/ logs. Not verified: real phone/gateway, only German light. Land after the 2.0.5 stack, rebase + new beta bump, before or with TASK-4009; AC1 tick after OMP-ux-designer approval.

2027-01-01 07:39 OMP-ux-designer approved AC1 on bba76211e (old 31 green 2 red = the two AC1 tests; new 33/33; evaluate 0 FAIL; dot round, text beside, badge not off screen at 320 px); evidence _evidence/task-4010-ac1/ (voor-na-4010-ac1.png, oud.txt, nieuw.txt, evaluate.txt). Not seen: real phone/gateway. Task not Done: commit not landed.

2026-12-31 23:17 Claude-webui, AC2 only: ovrFmt() in v2.js writes every value in °C with one decimal and without the C, as on Home (60.0°), except MsgID 58, the heat curve ratio, which keeps two decimals. override-rule-3976 with the real functions and the real table of units: red on the old code ('60.00 °C'), 12 of 12 green with the change; bar and L/min did not change. Not looked at in a browser or on a real gateway yet. AC1 (the status line of At a glance) is the work of Claude-ux-designer2 in lane/claude-4010 and is not in this commit.

2027-01-01 09:11 Claude-ux-designer2: AC1 rebased lane/claude-4010 7e6ebfc92 (2.0.5-beta.7, on dev 132d2e8d1, 1 commit; v2.css + 2 tests equal to approved bba76211e; task file in commit). NOT landed yet: override-home-3976 rerun on this base pending Chrome slot.

2027-01-01 09:21 Claude-webui Chrome combo run 2.0.5 stack 51/51 green (override-home-3976 31/31) on 36b9203a4; src/tests equal dev 071b55b4a.

2027-01-01 10:27 Claude-ux-designer2, AC1: rerun of override-home-3976 in Chrome after the rebase, on ff31d50c0 (dev 309848b45, 2.0.5-beta.7): 33 of 33 green, both AC1 tests included; evaluate --quick 0 FAIL, 1 warning (w5500.h header guard, older). This commit is the same change on dev f419089bc. Evidence: OTGW-field-data/_evidence/task-4010-ac1/ (nieuw-ff31d50c0.txt, na-rebase/). Not verified: a real phone or gateway.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on dev 91b6b0760 (2.0.5-beta.7): TASK-4010 AC2 temperature one decimal (60.0 deg, MsgID 58 keeps two) from 33a44e2f7; AC1 CSS status line (dot flex:none, badge own line at 375/320 German) from bba76211e/7e6ebfc92/91b6b0760. Evidence: AC2 test 12/12, AC1 override-home-3976 33/33 after rebase (ff31d50c0), evaluate 119/0 FAIL; Chrome combo 51/51 on 36b9203a4. Not verified: real gateway, other browsers.
<!-- SECTION:FINAL_SUMMARY:END -->

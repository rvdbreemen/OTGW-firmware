---
id: TASK-3795
title: 'Web UI: a changed setting can be lost while the page saves'
status: In Review
assignee:
  - '@otgw-webui'
created_date: '2026-12-24T01:23:06Z'
updated_date: '2026-12-25T13:42:54Z'
field_updated_at:
  status: '2026-12-25T10:32:39.475Z'
  content: '2026-12-25T13:42:54.891Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_builds/artifacts-b2b/tests-3778/TASK_TEXT_lost_save.md
priority: medium
ordinal: 3751000
workflow_history:
  - at: '2026-12-24T01:23:06Z'
    status: To Do
  - at: '2026-12-24T08:52:05Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T12:56:49Z'
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-25T10:32:39Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
saveSettings() in src/OTGW-firmware/data/v2.js has two faults, both proven on the page of beta.774+ (the code dates from 2026-06-24):
1. A field that is changed again while the save runs loses the second change. The page writes the first value, says "Settings saved", shows the second value and clears the unsaved mark. The gateway keeps the first value. Cause: the answer handler copies the current value instead of the sent one, and the end of the save clears every unsaved change.
2. When the gateway does not answer, the page says nothing. The save has no time limit. After 30 s there was no message; the save bar was still there.
A connection that closes does give "Save failed".

One save of 71 was lost on the OTGW32 test unit on 2026-12-23 at 23:52:54. That case is not explained: nobody recorded the request or the message. It is not proven that one of these faults caused it.

Evidence: OTGW-field-data/_builds/artifacts-b2b/tests-3778/lost-save.log (browser test with a simulated gateway) and lost-save.mjs.
- Case 1: typed 8.5 and saved, typed 4 during the save. The gateway got only 8.5, the field shows 4, unsaved 0, message "Settings saved".
- Case 2: typed 0 and saved, no answer for 30 s. The gateway keeps 8.5, the field shows 0, no message.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A field changed during a save keeps its unsaved mark and its value, and the next save writes it. A test on the real page is red on the old page and green after.
- [x] #2 A save without an answer ends with "Save failed" within 15 s, and all changes that were not confirmed stay unsaved. The test is red on the old page and green after.
- [x] #3 Of several settings in one save, those that the gateway confirmed lose their unsaved mark when a later one fails.
- [x] #4 python evaluate.py --quick shows no new FAIL, and the other settings tests are green.
- [x] #5 The bench-tester saves a setting on a test unit with the new page, and the value is read back.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
One save at a time; each write has a 12 s limit; a value stays unsaved until the gateway confirms that same value; the redraw after a save keeps the focus. Test first on the real page (tests/webui/settings-save-lost-3795.test.mjs), red on the page of d2b215cc9, green on the fix. Same commit as TASK-3778.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Goes along with this task, after RC2, in one commit (The Boss, 2026-12-24): a boiler power row in SAT Settings can show an old setting. When the row "Boiler capacity" or "Boiler minimum power" is not on the screen at the moment the boiler stops reporting its power, satPwrLock() in v2.js does not take over the value that the firmware saved meanwhile. When the row is drawn later, it shows the setting as the page first read it, until the page is loaded again. Nothing wrong is saved, because the page sends only fields that the user edited. Source: found by otgw-architect, confirmed by otgw-webui by reading the code at cd110d539 (beta.796). NOT tested: there is no reproduction yet. The work starts with a test that shows it. When the test does not show it, nothing changes.

2026-12-24 otgw-docs: AC1 to AC5 are met, commit 5e07b5a9e (beta.832), in RC2. tests/webui/settings-save-lost-3795.test.mjs on the real page: 0 of 6 on the old page, 6 of 6 on the new one (_builds/artifacts-b2b/tests-3795r), 6 of 6 on eab86695c. AC1: the cases "another value typed during the save", "the old value typed back" and "Save pressed again during the save". AC2: the case "no answer: Save failed within 15 s and the change stays unsaved". AC3: the case "of two settings only the refused one stays unsaved". AC4: evaluate.py --quick on 6feaa496c, 2026-12-24 13:52: 111 passed, 0 failed, 1 warning (the SAT reference is not checked out in that tree); src, platformio.ini, build.py and evaluate.py are the same there as in eab86695c (RC2). Log: OTGW-field-data/_comms/evidence-20261224/evaluate_quick_6feaa496c.log. The other settings tests are green on eab86695c. AC5: ledger 2.0.0-beta.835+eab8669, 13:40: 5,5 typed in Boiler minimum power on the page of the OTGW32 is saved and read back as 5.5, then put back to 0, no page errors.

2026-12-24 otgw-docs: still open, so not Done: the boiler power row of the first note (satPwrLock). It has no reproduction yet; beta.832 changed only a comment there.

2026-12-24, otgw-webui, beta.867: a boiler power row that is not on the page when the boiler stops reporting its power showed the old value, 28 instead of the saved 35. sat-boiler-row-offscreen-3795.test.mjs: 2 of 3 red on the page of RC3 (row3795-dev.log), 3 of 3 green on the new page. Results: OTGW-field-data/_builds/artifacts-b2b/tests-867/result.txt.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: 5a890f661, made as 2.0.0-beta.867.

2026-12-25 11:32, coordinator: to In Review. Every criterion is ticked; the task waits for a field signal of 2.0.0-beta.883.

2026-12-25, otgw-ux-designer: the boiler power row that is off screen when the report ends shows the new value (35) on the page of a real gateway (.63, 2.0.0-beta.883+240132f), in Chrome and Firefox. The status answers were changed in the browser. Not shown: that the firmware saves the value that a real boiler reports. That needs a device on the boiler side that answers MsgID 15; .63 has none (otgw-bench-63, 2026-12-25).

Source: OTGW-field-data/_comms/ux/review_3795_3819_3822_3823_real_883_2026-12-25.md, evidence in _comms/ux/real-883-2026-12-25/. This is not a field signal for the Done rule.
<!-- SECTION:NOTES:END -->

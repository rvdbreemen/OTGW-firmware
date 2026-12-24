---
id: TASK-3795
title: 'Web UI: a changed setting can be lost while the page saves'
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-24T01:23:06Z'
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
- [ ] #1 A field changed during a save keeps its unsaved mark and its value, and the next save writes it. A test on the real page is red on the old page and green after.
- [ ] #2 A save without an answer ends with "Save failed" within 15 s, and all changes that were not confirmed stay unsaved. The test is red on the old page and green after.
- [ ] #3 Of several settings in one save, those that the gateway confirmed lose their unsaved mark when a later one fails.
- [ ] #4 python evaluate.py --quick shows no new FAIL, and the other settings tests are green.
- [ ] #5 The bench-tester saves a setting on a test unit with the new page, and the value is read back.
<!-- AC:END -->

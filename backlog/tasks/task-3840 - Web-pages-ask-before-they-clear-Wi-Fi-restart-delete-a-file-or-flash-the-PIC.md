---
id: TASK-3840
title: Web pages ask before they clear Wi-Fi, restart, delete a file or flash the PIC
status: In Review
assignee:
  - '@otgw-webui'
created_date: '2026-12-25T06:42:18Z'
updated_date: '2026-12-26T16:32:33Z'
field_updated_at:
  status: '2026-12-26T13:56:52.855Z'
  content: '2026-12-26T16:32:33.295Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_unreviewed_screens_2026-12-25.md
priority: high
ordinal: 3796000
workflow_history:
  - at: '2026-12-25T06:42:20Z'
    status: To Do
  - at: '2026-12-26T13:56:52Z'
    from: To Do
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
File Explorer clears the Wi-Fi network, restarts the gateway and deletes a file without asking. The warning before a PIC flash is only in a tooltip, and touch screens normally do not show tooltips.

Robert, interactive, 2026-12-25 02:00: "A al in 2.0.0", with in the option text "B tot en met E gaan naar 2.0.1".

Items 1, 2 and 3 of the review. Source: the review of the screens that had no review yet. It names the places in the code. The findings come from reading the code of beta.883, not from a browser or a unit.

No PIC is flashed for this task: the test intercepts the request.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 File Explorer asks before it clears the Wi-Fi network and before a restart; Cancel sends no request
- [x] #2 File Explorer asks before it deletes a file and names the file; Cancel sends no request
- [x] #3 PIC flash asks in a dialog with the file, the installed version, the new version and the existing warning; Cancel sends no request
- [x] #4 A page test per button is red on the old page and green on the new one, for Cancel and for OK
- [x] #5 New texts are in all five languages where the page has language packs
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-25 about 07:38, on the confirmation before a PIC flash with both versions and the power warning: "Voorstel (Recommended)".

2026-12-26 otgw-webui (version in the commit of this note). File Explorer asks before Reset Wireless, ReBoot and Delete (with the file name); a PIC flash asks in a dialog with the file, the version on the PIC, the version in the file and the risk. Cancel sends no request, OK sends one. Page tests, headless Chrome, the request is intercepted, no PIC was flashed: confirm-before-loss-3840 3 of 3 (old page 0 of 3), pic-flash-confirm-3840 10 of 10 (old page 0 of 10), all five languages. diyless-power-cut-3709 22 of 22, pic-flash-status 14 of 14, pic-table-390 4 of 4. Evaluate 114 passed, 0 failed. File Explorer has no language packs, so its questions are English. Not tested: a real gateway. The German, Greek and Italian questions have not been read by a native speaker.

2026-12-26 otgw-webui, on the RC3 stack: pic-flash-confirm-3840 10 of 10 (13:47), confirm-before-loss-3840 3 of 3 (13:51), diyless-power-cut-3709 22 of 22 (14:04), all green. An independent review found no blocker; the designer approved the ten questions. For later: shortly after a newer hex file was fetched, the question can still name the old file version, because the page reads the list only once, 2 s after the request; the right file is flashed. Not tested: a real gateway.

2026-12-26 otgw-docs, logs opened and read, on dev in c5e4d3768 (beta.991). confirm-before-loss-3840: 3 of 3 green, 0 of 3 on the old page. pic-flash-confirm-3840: 10 of 10 green, 0 of 10 on the old page (OTGW-field-data/_builds/artifacts-b2b/tests-3840/). Each test tries Cancel (no request) and OK (one request). #5: the question about the PIC is there in five languages; File Explorer has no language packs, so its questions are English. No PIC was flashed. Not tested: a real gateway.

2026-12-26 otgw-docs: the sizes of the builds with this work are in the note on #13 of TASK-3835.
<!-- SECTION:NOTES:END -->

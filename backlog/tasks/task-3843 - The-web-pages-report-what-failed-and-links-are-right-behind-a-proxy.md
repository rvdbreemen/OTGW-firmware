---
id: TASK-3843
title: The web pages report what failed, and links are right behind a proxy
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-25T06:42:26Z'
updated_date: '2026-12-29T19:45:01Z'
field_updated_at:
  content: '2026-12-29T19:45:01.806Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_unreviewed_screens_2026-12-25.md
priority: medium
ordinal: 3799000
workflow_history:
  - at: '2026-12-25T06:42:28Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A refused OT-Direct override, a failed PIC download, delete or update check, and an upload that is stored under a shorter name can pass without a message. Error messages in Log and Diagnose vanish after 2.6 seconds. Some download links start at the root of the site.

Robert, interactive, 2026-12-25 02:00: "A al in 2.0.0", with in the option text "B tot en met E gaan naar 2.0.1".

Items 7, 8, 9, 10 and 13 of the review. Source: the review of the screens that had no review yet. It names the places in the code. The findings come from reading the code of beta.883, not from a browser or a unit.

Item 10, the download links, was not tried behind a proxy.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Item 7: a refused OT-Direct override shows the message of the firmware next to Apply, and the input stays until it is accepted
- [ ] #2 Item 8: PIC firmware download, delete and update check always end in one visible result: done, or failed with the status
- [ ] #3 Item 9: File System checks the length of the name and the free space before the upload, as File Explorer does
- [ ] #4 Item 10: the download links in File System and the settings backup on the update page are relative to the page and encoded; Delete keeps the path as it is
- [ ] #5 Item 13: error messages in Log and Diagnose stay until the next command
- [ ] #6 A page test per item is red on the old page and green on the new one
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->

---
id: TASK-3844
title: Readable colours, map text and wording
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-25T06:42:29Z'
updated_date: '2026-12-29T19:45:03Z'
field_updated_at:
  content: '2026-12-29T19:45:03.176Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_unreviewed_screens_2026-12-25.md
priority: medium
ordinal: 3800000
workflow_history:
  - at: '2026-12-25T06:42:31Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Some texts in File Explorer and on the update page have too little contrast, the text on the connection map is small on a phone, some wording under Advanced, System is jargon, and the safeboot page does not say which gateway it is.

Robert, interactive, 2026-12-25 02:00: "A al in 2.0.0", with in the option text "B tot en met E gaan naar 2.0.1".

Items 14, 15, 16 and 17 of the review. Source: the review of the screens that had no review yet. It names the places in the code. The findings come from reading the code of beta.883, not from a browser or a unit. The contrast values are computed and the text size on a phone is an estimate.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Item 14: the texts and buttons named there have a contrast of at least 4.5 to 1, in the light and the dark theme
- [ ] #2 Item 15: the text on the connection map is larger on a phone, as the graph already does
- [ ] #3 Item 16: "OTA sketch / filesystem upload" has a plain and correct name, the two setup wizards have an explanation, and "Home" is no longer listed as a device action
- [ ] #4 Item 17: the safeboot page shows the name, the IP address and the version of the gateway
- [ ] #5 A page test per item is red on the old page and green on the new one
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->

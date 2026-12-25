---
id: TASK-3840
title: Web pages ask before they clear Wi-Fi, restart, delete a file or flash the PIC
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-25T06:42:18Z'
updated_date: '2026-12-25T08:54:06Z'
field_updated_at:
  content: '2026-12-25T08:54:06.972Z'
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
- [ ] #1 File Explorer asks before it clears the Wi-Fi network and before a restart; Cancel sends no request
- [ ] #2 File Explorer asks before it deletes a file and names the file; Cancel sends no request
- [ ] #3 PIC flash asks in a dialog with the file, the installed version, the new version and the existing warning; Cancel sends no request
- [ ] #4 A page test per button is red on the old page and green on the new one, for Cancel and for OK
- [ ] #5 New texts are in all five languages where the page has language packs
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-25 about 07:38, on the confirmation before a PIC flash with both versions and the power warning: "Voorstel (Recommended)".
<!-- SECTION:NOTES:END -->

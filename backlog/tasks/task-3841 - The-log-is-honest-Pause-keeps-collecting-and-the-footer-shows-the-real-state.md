---
id: TASK-3841
title: 'The log is honest: Pause keeps collecting, and the footer shows the real state'
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-25T06:42:21Z'
updated_date: '2026-12-29T19:44:59Z'
field_updated_at:
  content: '2026-12-29T19:44:59.120Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_unreviewed_screens_2026-12-25.md
priority: medium
ordinal: 3797000
workflow_history:
  - at: '2026-12-25T06:42:23Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
During Pause the page does not store the lines that arrive. Download, Auto-download and Capture then miss them, and nothing marks the gap. The footer of the log always says "live", also when the connection is gone, and the rate keeps its last value.

Robert, interactive, 2026-12-25 02:00: "A al in 2.0.0", with in the option text "B tot en met E gaan naar 2.0.1".
On Pause, interactive, 02:02: "Beeld bevriezen (Recommended)", with the option text "Het beeld staat stil, maar de pagina blijft regels verzamelen. Na de pauze staan ze er alsnog."

Items 5 (option A) and 6 of the review, and the knob of the registration switch, which the review adds to this group. Source: the review of the screens that had no review yet. It names the places in the code. The findings come from reading the code of beta.883, not from a browser or a unit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Item 5: Pause freezes the view and keeps collecting, and shows "Paused, N new lines"; after Pause the lines are there, also in Download, Auto-download and Capture
- [ ] #2 Item 6: the footer shows the existing link state (live, reconnecting or paused), and the rate also counts down without new frames
- [ ] #3 The knob of the registration switch has a contrast of at least 3 to 1 in the dark theme, on and off; the light theme stays the same
- [ ] #4 A page test per item is red on the old page and green on the new one
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->

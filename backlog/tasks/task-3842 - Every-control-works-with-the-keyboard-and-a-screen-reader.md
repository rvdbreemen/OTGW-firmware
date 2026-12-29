---
id: TASK-3842
title: Every control works with the keyboard and a screen reader
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-25T06:42:24Z'
updated_date: '2026-12-29T19:45:00Z'
field_updated_at:
  content: '2026-12-29T19:45:00.448Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_unreviewed_screens_2026-12-25.md
priority: medium
ordinal: 3798000
workflow_history:
  - at: '2026-12-25T06:42:25Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Some controls work only with a mouse or a finger: the chips in Log, Values and Graph, the OT Support cells, the Statistics column headers, the folders in File System, the PIC icons and the override badge on the connection map. The update page does not announce progress or errors.

Robert, interactive, 2026-12-25 02:00: "A al in 2.0.0", with in the option text "B tot en met E gaan naar 2.0.1".

Items 4, 11 and 12 of the review. Source: the review of the screens that had no review yet. It names the places in the code. The findings come from reading the code of beta.883, not from a browser or a unit.

Item 12, the live log that may flood a screen reader: the effect is not measured.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Item 4: the controls named there are real buttons that work with the keyboard; the chips carry aria-pressed; the look stays the same
- [ ] #2 Item 11: the update page announces progress with role=status and errors with role=alert, and has a title and lang="en"; the success page has a title and lang="en" too
- [ ] #3 Item 12: the OpenTherm log has aria-live="off", and Diagnose adds only the new text
- [ ] #4 A page test per item, and for item 4 per group of controls, is red on the old page and green on the new one
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->

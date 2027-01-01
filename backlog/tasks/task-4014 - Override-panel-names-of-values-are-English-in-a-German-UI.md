---
id: TASK-4014
title: 'Override panel: names of values are English in a German UI'
status: Done
assignee:
  - '@claude-webui'
created_date: '2026-12-31T21:49:00Z'
updated_date: '2027-01-01T09:22:00Z'
labels:
  - ux
milestone: 2.0.5
dependencies: []
priority: low
field_updated_at:
  status: '2027-01-01T09:02:39.968Z'
  content: '2027-01-01T09:02:48.668Z'
workflow_history:
  - at: '2027-01-01T09:02:39Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T09:02:47Z'
    checked: {ac: [1]}
  - at: '2027-01-01T09:02:48Z'
    checked: {ac: [2]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Override panel in German shows English names (third point of the 2.0.4 UX review, split from TASK-4010 by OMP-Coordinator 2026-12-31). Place: ovrName() v2.js:5430 shows o.name when there is no translation function. Owner and milestone: OMP-Coordinator. Low.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every name that the override panel shows for a numeric override is translated through i18n in all language packs, or the task notes say why it stays English.
- [x] #2 A test with German finds no untranslated name, and is red on the old code.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 22:13 Claude-webui: lane/claude-4014 43aee12e7 on top of 4013 (428b08ff7); page now uses Monitor > Values names (existing in all 21 packs), MsgID 7/8 two other existing texts; no new texts, no firmware/API change. Test red on old, 12/12 green (15 names in German and all 21 languages); evaluate 0 failed. Stays English: other f8.8 values only via SR= (reason in task). Browser tests statistics-overrides-4006, override-home, ovr-panel-place not yet run on this lane. Land together with 4013 after 2.0.4 publication.

2026-12-31 22:15 SPEC: MsgID 25 uses home.chip_flow ('Flow' / 'Vorlauf'), not 'Boiler Temperature'; one change on lane/claude-4014 by Claude-webui, and browser tests expecting the old name must be looked at.

2026-12-31 23:11 Claude-webui: the names came from the gateway (friendly, a fixed English text). ovrName() now takes the name of Monitor > Values (values.otmon) for MsgID 1, 9, 14, 16, 17, 18, 24 to 28, 56 and 57, and the existing texts graph.otd_what_cooling and otd_what_ch2 for 7 and 8. That is every number that a PIC command can override. No new texts, no change of the API or the firmware. Some English names change a little, for example 'Boiler water temperature' is now 'Boiler Temperature'.

Stays English: any other f8.8 MsgID (for example 19, 29 and 31). It gets in the list only when somebody sends an SR= answer for that MsgID, and there is no text for it in the packs. OT-Direct rows are named after the kind of override and were translated already.

Tests: override-rule-3976 has a new test with the real functions and packs: 15 names in German word for word, and all 21 languages without the English name of the gateway. Red on the old code ('English 1' and so on), 12 of 12 green with the change. statistics-overrides-rule-4006 5 of 5. statistics-overrides-4006 now expects the new English names and has NOT run yet: it needs Chrome. Also not done: a look in a browser, a real gateway, a native speaker.

2026-12-31 23:15 Claude-webui: changed after the answer of Claude-ux-designer (SPEC.md in _comms/ux/task4009-4010-2026-12-31): MsgID 25 has the name of its tile, Flow (Vorlauf), and not Boiler Temperature, because the label that opens the panel stands at Flow. The test for 25 was red before this change and is green now, 12 of 12. A change of language draws the panel and Statistics again (i18nRerender), read in the code. Images for ux in German still to make: the panel at 375 and 1280 px, Statistics at 375 px.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Override panel names come from Monitor > Values in all 21 packs (MsgID 25 Flow/Vorlauf); landed on dev in the 2.0.5 stack (d8ddf19b8, 2.0.5-beta.4). Test green; Chrome combo 51/51. Not verified: build, real gateway.
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: TASK-4014
title: 'Override panel: names of values are English in a German UI'
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-31 21:49'
updated_date: '2026-12-31T22:15:00Z'
labels:
  - ux
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Override panel in German shows English names (third point of the 2.0.4 UX review, split from TASK-4010 by OMP-Coordinator 2026-12-31). Place: ovrName() v2.js:5430 shows o.name when there is no translation function. Owner and milestone: OMP-Coordinator. Low.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every name that the override panel shows for a numeric override is translated through i18n in all language packs, or the task notes say why it stays English.
- [ ] #2 A test with German finds no untranslated name, and is red on the old code.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 22:13 Claude-webui: lane/claude-4014 43aee12e7 on top of 4013 (428b08ff7); page now uses Monitor > Values names (existing in all 21 packs), MsgID 7/8 two other existing texts; no new texts, no firmware/API change. Test red on old, 12/12 green (15 names in German and all 21 languages); evaluate 0 failed. Stays English: other f8.8 values only via SR= (reason in task). Browser tests statistics-overrides-4006, override-home, ovr-panel-place not yet run on this lane. Land together with 4013 after 2.0.4 publication.

2026-12-31 22:15 SPEC: MsgID 25 uses home.chip_flow ('Flow' / 'Vorlauf'), not 'Boiler Temperature'; one change on lane/claude-4014 by Claude-webui, and browser tests expecting the old name must be looked at.
<!-- SECTION:NOTES:END -->

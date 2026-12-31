---
id: TASK-4014
title: 'Override panel: names of values are English in a German UI'
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-31 21:49'
updated_date: '2026-12-31T21:49:00Z'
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

---
id: TASK-3932
title: >-
  OTGW-site: native-speaker review of the machine-translated pages (de, it, and
  the new languages after machine translation)
status: To Do
assignee: []
created_date: '2026-12-29T10:55:47Z'
updated_date: '2026-12-29T19:45:16Z'
field_updated_at:
  content: '2026-12-29T19:45:16.707Z'
labels:
  - i18n
  - docs
milestone: 2.1.0
dependencies: []
priority: medium
type: task
ordinal: 3886000
workflow_history:
  - at: '2026-12-29T10:56:04Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked for the OTGW site in all firmware countries and the remaining EU official languages (DM 1587423637412118540, 2026-12-29 ~12:20). The site translations are machine translations first; this task tracks the native-speaker review.

Repo: D:/Users/Robert/Documents/GitHub/RvdB/OTGW-site. Today en is the base; nl, de, el and it exist; de and it are machine translations, not yet reviewed by native speakers (README line 11). The new EU languages from the translation task arrive as machine translations too and need the same review path.

Background: the translate_webui_otgw-firmware skill uses a named native reviewer per language (TASK-1724 #1).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 For every machine-translated language there is a named native reviewer recorded, or the page keeps an explicit "not yet reviewed" (machine translation) label.
- [ ] #2 The site README records which languages are reviewed and by whom, and which are still unreviewed machine translations.
- [ ] #3 The existing machine translations de and it are reviewed or keep their "not yet reviewed" label.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->

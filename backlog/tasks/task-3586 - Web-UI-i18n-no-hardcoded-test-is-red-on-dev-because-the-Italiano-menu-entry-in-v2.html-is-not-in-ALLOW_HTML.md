---
id: TASK-3586
title: >-
  Web UI: i18n-no-hardcoded test is red on dev because the Italiano menu entry
  in v2.html is not in ALLOW_HTML
status: To Do
assignee: []
created_date: '2026-12-19T11:58:22Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1479000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On origin/dev (4be94b44d) tests/webui/i18n-no-hardcoded.test.mjs fails: v2.html line 57 text node 'Italiano' is an untranslated English text. It is an endonym on purpose (every language is listed under its own name). Root cause: the unslotted 2.x ports of TASK-3581 and TASK-3566 landed without the language packs, the allow-list entry and the asset-header regeneration. Fix: ALLOW_HTML entry with a short reason.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 ALLOW_HTML has an entry for the Italiano endonym with a short comment
- [ ] #2 tests/webui/i18n-no-hardcoded.test.mjs: red on dev (counts recorded), green on the fix
- [ ] #3 Neighbour tests stay green: i18n-lang, lang-menu
<!-- AC:END -->

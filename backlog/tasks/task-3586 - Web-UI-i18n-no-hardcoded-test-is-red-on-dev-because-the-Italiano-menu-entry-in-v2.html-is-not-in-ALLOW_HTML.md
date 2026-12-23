---
id: TASK-3586
title: >-
  Web UI: i18n-no-hardcoded test is red on dev because the Italiano menu entry
  in v2.html is not in ALLOW_HTML
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T11:58:22Z'
updated_date: '2026-12-23T06:41:15Z'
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
- [x] #1 ALLOW_HTML has an entry for the Italiano endonym with a short comment
- [x] #2 tests/webui/i18n-no-hardcoded.test.mjs: red on dev (counts recorded), green on the fix
- [x] #3 Neighbour tests stay green: i18n-lang, lang-menu
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-webui, B2 evidence audit on the files of 7f052640f, logs and screenshots in OTGW-field-data/_comms/b2-bench/webui/: ALLOW_HTML holds the Italiano endonym with a comment (i18n-no-hardcoded.test.mjs:58-59); i18n-no-hardcoded red on c1be9a281~1 (2 pass, 1 fail), green 3/3; lang-menu 7/7; i18n-lang 6/6.

2026-12-23 otgw-docs, done sweep on Robert's order (typed 06:50, relayed by the coordinator). Tests named "rerun" ran this morning on 3b2ecd4ce, one file at a time.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: ALLOW_HTML has the Italiano endonym with a comment (i18n-no-hardcoded.test.mjs:58-59).
AC2: i18n-no-hardcoded red on c1be9a281~1 (2 pass, 1 fail), green 3/3, rerun today.
AC3: rerun today: i18n-lang 6/6, lang-menu 7/7.
Not verified: nothing beyond the host tests; the change is a test allow-list entry.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

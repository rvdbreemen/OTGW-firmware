---
id: TASK-3585
title: >-
  Web UI packs: nl, de and el miss the English key
  settings.label.mqtthaforceupdate (TASK-3581); i18n-lang packs-cover-keys test
  is red on dev
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T11:55:06Z'
updated_date: '2026-12-23T06:41:00Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1478000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On origin/dev (4be94b44d) tests/webui/i18n-lang.test.mjs 'i18n packs cover the English keys with the same placeholders' fails: de.json misses settings.label.mqtthaforceupdate (nl and el too). Root cause: the unslotted 2.x ports of TASK-3581 and TASK-3566 landed without the language packs, the allow-list entry and the asset-header regeneration. Fix: translate the key into nl, de and el with the translate_webui skill rules (glossary, placeholders).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 nl, de and el carry settings.label.mqtthaforceupdate, translated per the glossary
- [x] #2 tests/webui/i18n-lang.test.mjs packs-cover-keys: red on dev (counts recorded), green on the fix
- [x] #3 Neighbour Node tests stay green: i18n-no-hardcoded, i18n-followups, i18n-remote-packs-3566
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-webui, B2 evidence audit on the files of 7f052640f, logs and screenshots in OTGW-field-data/_comms/b2-bench/webui/: i18n-lang red on 4baf3711e~1 (5 pass, 1 fail), green 6/6; neighbours i18n-no-hardcoded 3/3, i18n-followups 4/4, i18n-remote-packs-3566 13/13. AC1 left open: nl, de, el and it carry the label, but the Greek text says room temperature as 'dwmatiou' where i18n/glossary.md row 15 says 'thermokrasia xwrou'.

2026-12-22 otgw-webui, fix on lane/b2-ui-fix, not in beta.723: the two Greek strings that said room temperature as 'dwmatiou' (el.json settings.label.mqtthaforceupdate and kv_i_not_applied) now use the glossary term 'xwrou' (42 other uses). nl, de and it already follow the glossary. i18n-lang 6/6, i18n-no-hardcoded 3/3.

2026-12-23 otgw-docs, done sweep on Robert's order (typed 06:50, relayed by the coordinator). Tests named "rerun" ran this morning on 3b2ecd4ce, one file at a time.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: nl, de, el and it carry settings.label.mqtthaforceupdate; the Greek text now uses the glossary term for room (35432b9f6, in beta.750).
AC2: i18n-lang red on the old code (5 pass, 1 fail), green 6/6, rerun today.
AC3: rerun today: i18n-no-hardcoded 3/3, i18n-followups 4/4, i18n-remote-packs-3566 13/13.
Not verified: translations not read by a native speaker.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->

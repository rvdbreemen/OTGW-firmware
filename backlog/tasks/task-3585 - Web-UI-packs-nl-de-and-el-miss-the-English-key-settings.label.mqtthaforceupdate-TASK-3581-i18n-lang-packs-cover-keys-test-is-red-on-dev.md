---
id: TASK-3585
title: >-
  Web UI packs: nl, de and el miss the English key
  settings.label.mqtthaforceupdate (TASK-3581); i18n-lang packs-cover-keys test
  is red on dev
status: To Do
assignee: []
created_date: '2026-12-19T11:55:06Z'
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
- [ ] #1 nl, de and el carry settings.label.mqtthaforceupdate, translated per the glossary
- [ ] #2 tests/webui/i18n-lang.test.mjs packs-cover-keys: red on dev (counts recorded), green on the fix
- [ ] #3 Neighbour Node tests stay green: i18n-no-hardcoded, i18n-followups, i18n-remote-packs-3566
<!-- AC:END -->

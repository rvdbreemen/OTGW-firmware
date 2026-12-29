---
id: TASK-3929
title: 'Web UI: Polish (pl) language pack'
status: To Do
assignee: []
created_date: '2026-12-29T10:40:26Z'
updated_date: '2026-12-29T19:45:11Z'
field_updated_at:
  content: '2026-12-29T19:45:11.823Z'
labels:
  - i18n
  - webui
milestone: 2.1.0
dependencies: []
priority: high
type: feature
ordinal: 3883000
workflow_history:
  - at: '2026-12-29T10:40:40Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked (DM 1587419759715033101, 2026-12-29 ~12:00), verbatim: "Zet vertaal taken voor UI klaar voor 2.0.1". This task is the Polish (pl) web UI language pack, the first new language after en/nl/de/el/it.

Why now: the country snapshot of 2026-12-29 has 1 unit in Poland, and the existing packs nl/de/el/it are 100% complete against the 2038 English keys (0 missing, 171 obsolete extra keys each); pl has no pack yet.

Scope follows TASK-1724 (Web UI: a third language on request, PL first then FR/IT once a named native reviewer commits) and the translate_webui_otgw-firmware skill. TASK-1724 #1 (a named native reviewer) and TASK-1724 #2 (font coverage: Inter covers only 2 of 18 Polish diacritics) must be settled for pl.

Context: 20 opt-in units, geolocated per country: NL 12, UK 3, BE 1, DE 1, PL 1, IT 1, GR 1. Web UI packs: en built-in, nl/de/el local (i18n/packs.json "local"), it remote ("remote"). Translations are UI only: firmware, API, MQTT and logs stay English. Do not include OTGW-site pages (separate).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Complete pl pack for all English keys (2038 keys, i18next v4 JSON like i18n/nl.json), with placeholder parity and no missing keys.
- [ ] #2 Named native reviewer committed (TASK-1724 #1) and the font coverage decision made (TASK-1724 #2: Inter covers only 2 of 18 Polish diacritics; fallback or embedded coverage decided), with red/green evidence.
- [ ] #3 pl added to i18n/packs.json (local or remote per the size/load decision), release manifest and Pages remote pack if remote, build staging test expectations, language menu and browser language detection.
- [ ] #4 Existing i18n tests pass (coverage, placeholders, no-hardcoded, remote packs 3566), evaluate --quick is green, and a web UI screenshot per language/theme is captured (site/UI harness as available).
- [ ] #5 Docs note in the translation skill and web UI help.
- [ ] #6 Firmware, API, MQTT and logs stay English; no OTGW-site pages in this task.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: blocked by TASK-1724 #1 (named native reviewer) and TASK-1724 #2 (font coverage decision for Polish diacritics). The backlog CLI --add-dep/--dep hung twice on this dependency and was not applied, so it is recorded here instead.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->

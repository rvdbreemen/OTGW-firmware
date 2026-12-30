---
id: TASK-3933
title: 'Web UI: remaining EU language packs (17 languages) for 2.0.1'
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-29T10:56:49Z'
updated_date: '2026-12-30 00:04'
labels:
  - i18n
  - webui
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3887000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked (DM 1587423941482512419, 2026-12-29 ~12:25), verbatim: "Do hetzelfde voor de webUI van de firmware. Voor 2.0.1". This task extends the firmware web UI translation coverage to all remaining EU official languages for release 2.0.1.

Context: TASK-3929 (Polish, high) and TASK-3930 (French, medium) already cover pl and fr. The remaining EU official languages for the web UI packs (17) are: bg, cs, da, es, et, fi, ga, hr, hu, lt, lv, mt, pt, ro, sk, sl, sv (EU 24 minus the existing en/nl/de/el/it and new pl/fr; Luxembourgish is not an EU official language). Irish (ga) and Maltese (mt) are co-official with English and are lowest priority. Faroese/Icelandic are not EU; no other languages.

Existing packs: en built-in, nl/de/el local (i18n/packs.json "local"), it remote ("remote"); 2038 English keys, 0 missing, 171 obsolete extra keys each. Translations are UI only: firmware, API, MQTT and logs stay English.

Recommended phase order (group by similarity): es, pt, da, sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga. All new packs must be REMOTE (packs.json "remote", Pages/manifest, downloaded on demand) so the firmware image size does not grow; check staging tests and image size.

Scope tooling: translate_webui_otgw-firmware skill and i18n/glossary.md; tests in tests/webui (i18n-lang, i18n-placeholders, i18n-no-hardcoded, i18n-remote-packs-3566); scripts/check_pages_release; evaluate.py --quick.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A complete pack per language (2038 keys, placeholder parity, no missing keys) is generated/translated with the translate_webui_otgw-firmware skill and labelled as machine translation until reviewed.
- [ ] #2 All new packs are REMOTE (i18n/packs.json remote, Pages/manifest, downloaded on demand) so the firmware image size does not grow; staging tests and the image size are checked.
- [ ] #3 Font coverage decisions per script are made (Bulgarian Cyrillic, Polish/Latvian/Lithuanian/Czech/Slovak/Slovene/Croatian/Maltese/Irish diacritics; Inter has no Greek glyphs for el already handled; check each new script) with evidence.
- [ ] #4 Language menu and browser language detection cover all new languages.
- [ ] #5 i18n tests pass (coverage, placeholders, no-hardcoded, remote packs 3566), check_pages_release and evaluate.py --quick are green.
- [ ] #6 Docs and skill glossary are updated; firmware, API, MQTT and logs stay English; optional screenshots per language batch.
- [ ] #7 Phase order followed or justified: es, pt, da, sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga (grouping recommended).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).

Phase 1 (es, pt, da) done on lane/task-3933 (2026-12-30). Added remote packs i18n/es.json, i18n/pt.json, i18n/da.json: 2037/2037 English keys each, 0 missing, 0 extra, placeholder parity 0 diffs, no empty values (node check against I18N_EN in v2.js). Translations made with the translate_webui_otgw-firmware workflow (translate in 4 chunks, two adversarial reviews, editor pass); rtel.dlg_* kept equal to English (ADR-302 dec 9) and rtel.badge_on/off kept online/offline. Wiring: i18n/packs.json remote [it, es, pt, da]; v2.js I18N_LANGS/I18N_REMOTE; v2.html menu entries with data-remote=1; flags es.svg/pt.svg/da.svg (CSS rules in v2.css); glossary sections Español/Português/Dansk; docs/MANUAL.md language list (8 languages, remote list).

Evidence (AC2/AC5 so far): stage_i18n_packs stages only nl/de/el = 139,545 bytes before and after the change (identical to origin/dev), so LittleFS and the image size do not grow. Tests green, one file per call: i18n-lang 6/6, i18n-placeholders 2/2, i18n-no-hardcoded 3/3, i18n-remote-packs-3566 13/13, i18n-telemetry-consent-sync 22/22, settings-help-pack-keys-2927 8/8, lang-menu (Chrome) 9/9; evaluate.py --quick 115 pass / 1 warning / 0 fail. check_pages_release.py needs a published tag, not run here. Remaining: sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga (14 languages).
<!-- SECTION:NOTES:END -->

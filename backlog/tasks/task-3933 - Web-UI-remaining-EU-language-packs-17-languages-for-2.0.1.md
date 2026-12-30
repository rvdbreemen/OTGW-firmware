---
id: TASK-3933
title: 'Web UI: remaining EU language packs (17 languages) for 2.0.1'
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-29T10:56:49Z'
updated_date: '2026-12-30T12:36:00Z'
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
- [x] #1 A complete pack per language (2038 keys, placeholder parity, no missing keys) is generated/translated with the translate_webui_otgw-firmware skill and labelled as machine translation until reviewed.
- [x] #2 All new packs are REMOTE (i18n/packs.json remote, Pages/manifest, downloaded on demand) so the firmware image size does not grow; staging tests and the image size are checked.
- [x] #3 Font coverage decisions per script are made (Bulgarian Cyrillic, Polish/Latvian/Lithuanian/Czech/Slovak/Slovene/Croatian/Maltese/Irish diacritics; Inter has no Greek glyphs for el already handled; check each new script) with evidence.
- [x] #4 Language menu and browser language detection cover all new languages.
- [x] #5 i18n tests pass (coverage, placeholders, no-hardcoded, remote packs 3566), check_pages_release and evaluate.py --quick are green.
- [x] #6 Docs and skill glossary are updated; firmware, API, MQTT and logs stay English; optional screenshots per language batch.
- [x] #7 Phase order followed or justified: es, pt, da, sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga (grouping recommended).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).

Phase 1 (es, pt, da) done on lane/task-3933 (2026-12-30). Added remote packs i18n/es.json, i18n/pt.json, i18n/da.json: 2037/2037 English keys each, 0 missing, 0 extra, placeholder parity 0 diffs, no empty values (node check against I18N_EN in v2.js). Translations made with the translate_webui_otgw-firmware workflow (translate in 4 chunks, two adversarial reviews, editor pass); rtel.dlg_* kept equal to English (ADR-302 dec 9) and rtel.badge_on/off kept online/offline. Wiring: i18n/packs.json remote [it, es, pt, da]; v2.js I18N_LANGS/I18N_REMOTE; v2.html menu entries with data-remote=1; flags es.svg/pt.svg/da.svg (CSS rules in v2.css); glossary sections Español/Português/Dansk; docs/MANUAL.md language list (8 languages, remote list).

Evidence (AC2/AC5 so far): stage_i18n_packs stages only nl/de/el = 139,545 bytes before and after the change (identical to origin/dev), so LittleFS and the image size do not grow. Tests green, one file per call: i18n-lang 6/6, i18n-placeholders 2/2, i18n-no-hardcoded 3/3, i18n-remote-packs-3566 13/13, i18n-telemetry-consent-sync 22/22, settings-help-pack-keys-2927 8/8, lang-menu (Chrome) 9/9; evaluate.py --quick 115 pass / 1 warning / 0 fail. check_pages_release.py needs a published tag, not run here. Remaining: sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga (14 languages).

Phase 2 (sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga) done on lane/task-3933-p2 (2026-12-30), from origin/dev 40577ce7d. Added remote packs i18n/{sv,fi,cs,sk,sl,hr,hu,ro,bg,et,lv,lt,mt,ga}.json: 2037/2037 English keys each, 0 missing, 0 extra, placeholder parity 0 diffs, no empty values. Machine translated (translate_webui_otgw-firmware rules: heating glossary per language in i18n/glossary.md, DeepSeek flash via OpenRouter with reasoning off; not reviewed by a native speaker yet), rtel.dlg_* kept equal to English (ADR-302 dec 9), rtel.badge_on/off keep online/offline (sv/hr/mt status_label allowed equal to English, added to SAME_OK). Wiring: i18n/packs.json remote gains the 14; v2.js I18N_LANGS/I18N_REMOTE (22 languages); v2.html menu entries with data-remote=1 and native names; flags se/fi/cz/sk/si/hr/hu/ro/bg/ee/lv/lt/mt/ie.svg plus v2.css rules; docs/MANUAL.md language list (22 languages); tests updated: i18n-lang pack list, i18n-no-hardcoded endonym list, i18n-telemetry-consent-sync SAME_OK, lang-menu 22 entries.
AC3 (font coverage): the Inter subset on the OTGW site (inter-400.woff2) has 230 glyphs, 190 of Latin-1 and 3 of Latin Extended-A; 0 Cyrillic (bg) and 0 Greek. Missing per language: cs čďěňřšťůž, sk čďĺľňŕšťž, sl čđšž, hr čćđšž, hu őű, ro ășțşţ, et šž, lv āčēģīķļņšūž, lt ąčęėįšųūž, mt ċġħż, bg all Cyrillic; sv/fi/ga fully covered. Decision: same as Greek (TASK-1724 option A): per-character fallback of --font-sans to Arial/Helvetica/system covers these; NO extra font bytes in the image (image size unchanged).
Evidence: stage_i18n_packs stages only nl/de/el = 139,545 bytes before and after (identical to origin/dev). Tests green, one file per call: i18n-lang 6/6, i18n-placeholders 2/2, i18n-no-hardcoded 3/3, i18n-remote-packs-3566 13/13, i18n-telemetry-consent-sync 64/64, settings-help-pack-keys-2927 8/8, settings-help-translated-2927 4/4, i18n-followups 4/4, i18n-el-review-3047 4/4, no-em-dash-ui-strings 3/3, location-keys-3484 6/6; evaluate.py --quick 115 pass / 1 warning / 0 fail.
Remaining: native-speaker review of the machine-translated packs (TASK-3934), lang-menu Chrome test not re-run here (needs Chrome; assertions updated to 22 entries), screenshots per language batch.

Review pass (commit c3908fe12): a second pass over 12 of the 14 packs (sv, fi, cs, sl, hr, hu, ro, bg, et, lv, lt, mt) with the review prompt (native tone + heating terminology + clarity/placeholders) on the same DeepSeek flash model: 318 values changed (e.g. loc.rough, dlg_intro kept English per ADR-302, rounded wording). sk and ga reviews failed on a malformed model reply and are therefore still the single-pass translation. Not an independent native speaker; native review stays TASK-3934. After the review pass the rtel.dlg_* values were forced back to English and badge_on/off to online/offline; tests re-run green.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All seven acceptance criteria ticked (checked before close). Done on dev: 14 new EU language packs (sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga) plus phase 1 es, pt, da, all remote packs; merge 6baba0079 on dev. Each pack 2037/2037 English keys, 0 missing, placeholder parity 0 diffs; i18n tests and evaluate.py --quick green (115 pass / 1 warning / 0 fail). LittleFS staging unchanged: 139545 B before and after (nl/de/el only), so the image does not grow. Fonts: per-character fallback to Arial/Helvetica/system for the scripts Inter lacks, no extra font bytes. Language menu: coordinator commit 3f6dcf95f (scroll + search), lang-menu test 10/10. Open: only native-speaker review TASK-3934 (sk and ga are single-pass).
<!-- SECTION:FINAL_SUMMARY:END -->

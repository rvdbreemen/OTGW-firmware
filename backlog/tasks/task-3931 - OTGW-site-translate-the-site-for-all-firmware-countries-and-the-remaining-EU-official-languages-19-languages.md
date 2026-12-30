---
id: TASK-3931
title: >-
  OTGW-site: translate the site for all firmware countries and the remaining EU
  official languages (19 languages)
status: Done
assignee: []
created_date: '2026-12-29T10:55:30Z'
updated_date: '2026-12-30 00:41'
labels:
  - i18n
  - docs
milestone: 2.1.0
dependencies: []
priority: high
ordinal: 3885000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked (DM 1587423637412118540, 2026-12-29 ~12:20), verbatim: "Ik wil een vertaling van de OTGW site voor alle landen waar m'n firmware al is. Plus alle overige landen van Europa economische unie."

Repo: D:/Users/Robert/Documents/GitHub/RvdB/OTGW-site (static HTML, 4 pages per language: index, faq, flash, sat-vs-vtherm; workshop pages are EN only). Existing languages: en (base), nl, de, el, it; de and it are machine translations, not yet native-reviewed (README line 11).

Units by country (2026-12-29 snapshot): NL 12, UK 3, BE 1, DE 1, PL 1, IT 1, GR 1. English already covers UK/IE; fr covers BE-Wallonia and FR. EU official languages (24): bg, cs, da, de, el, en, es, et, fi, fr, ga, hr, hu, it, lt, lv, mt, nl, pl, pt, ro, sk, sl, sv. Missing on the site (19): bg, cs, da, es, et, fi, fr, ga, hr, hu, lt, lv, mt, pl, pt, ro, sk, sl, sv. Luxembourgish is not an EU official language (Luxembourg is covered by fr/de); Irish ga and Maltese mt are co-official with English: keep them in scope per "alle EU-landen" but lowest priority.

Site mechanics: each language is a directory of four HTML pages; the language dropdown is in assets/site.js; flags are assets/flags/<code>.svg (gb.svg for en, gr.svg for el); tools/check_site.py checks links, anchors, duplicate ids, img alt, title and viewport offline; sitemap.xml lists pages; README lists the language directories.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Phase 1: the firmware-country gaps pl and fr get all 4 pages each (index, faq, flash, sat-vs-vtherm), a flag, a language dropdown entry, hreflang and sitemap entries; check_site passes.
- [x] #2 Phase 2: the remaining EU languages es, pt, cs, sk, sl, hr, hu, ro, bg, da, sv, fi, et, lv, lt, mt, ga get all 4 pages each, machine-translated first and labelled as machine translation (like de/it today), each with a native-review follow-up per language.
- [x] #3 Maintenance-friendly approach: either a template plus per-language string files plus generator in the site repo, or documented per-language files; the recommendation is the generator so 24 languages x 4 pages stay in sync from one English source, with a check that every language has all pages and no stale source.
- [x] #4 hreflang links between all languages and sitemap entries for every language page.
- [x] #5 Flags for every language following the existing assets/flags pattern (gb for en, gr for el as today).
- [x] #6 check_site passes on the whole site.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).

Done 2026-12-30 on OTGW-site lane/site-i18n, pushed to main as cd4348e (merge f25e886 of origin/main after the Original OTGW rename 51a821e and language-choice feca288). Commits: 1519a60 phase 1 (generator + fr, pl), 92c36aa phase 2a (+ es, pt, cs, sk, sl, hr, hu, ro, bg, da), bdbd6ce phase 2b (+ sv, fi, et, lv, lt, mt, ga; English hreflang/dropdown/JSON-LD too), cd4348e sync with Original OTGW rename and 24-language assets/lang.js. All 24 EU official languages (en base + 23 translated directories) now have index.html, faq.html, flash.html and sat-vs-vtherm.html: 96 language pages, 4 pages each.

Maintenance: tools/i18n.py builds every language page and sitemap.xml from the English pages and i18n/<lang>.json catalogues (hash per English text block; protected inline tokens validated); tools/i18n.py check fails on missing/stale translations or stale generated pages and is a CI step in .github/workflows/pages.yml; tools/translate_i18n.py (OpenRouter) fills missing strings, never overwrites existing translations, prunes stale keys; tools/update_jsonld.py covers every language. English pages themselves now carry all 24 hreflang links, Open Graph alternates, JSON-LD inLanguage list and language dropdown. nl/de/el/it existing translations were imported into catalogues (localized Dutch wiki/manual links preserved via links map) and missing newest strings were filled; de/it/fr/pl and the 17 other EU languages are machine translations, labelled in README with a per-language native-review table pointing to TASK-3932.

Evidence: python tools/i18n.py check -> 'i18n check: 24 languages x 4 pages OK, 23 catalogues'; python tools/check_site.py -> 'checked 100 pages, 14396 references: 0 problem(s)'; node tools/check_lang.mjs -> all passed (including /fr/, /pl/flash.html direct links and fr-FR, pl-PL, mt-MT, pt-BR, sv-SE browser redirects); live GitHub Pages workflow 52647496229 succeeded on cd4348e; live check of 122 URLs (96 language pages, sitemap.xml, assets/lang.js, 24 flags) all HTTP 200, live /fr/ has lang=fr 25 hreflang links and no lang.js, live / has 24 menu items and 99 sitemap URLs. Screenshots localized only for en/nl/el/de/it; other languages use en screenshots (no broken assets). Native-speaker review of the machine translations is open in TASK-3932; no native review was done here, and translated page facts were not re-verified beyond machine translation.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
OTGW-site translated for all EU official languages: 24 languages x 4 pages, generator + catalogues + check, hreflang/sitemap/flags complete, check_site green, deployed live on https://otgw.vandenbreemen.net/ (main cd4348e). Existing nl/de/el/it translations preserved; machine translations (de, it, fr, pl, es, pt, cs, sk, sl, hr, hu, ro, bg, da, sv, fi, et, lv, lt, mt, ga) labelled in README and tracked for native review in TASK-3932.
<!-- SECTION:FINAL_SUMMARY:END -->

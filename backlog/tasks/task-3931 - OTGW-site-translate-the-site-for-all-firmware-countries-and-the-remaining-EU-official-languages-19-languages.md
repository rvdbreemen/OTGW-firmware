---
id: TASK-3931
title: >-
  OTGW-site: translate the site for all firmware countries and the remaining EU
  official languages (19 languages)
status: To Do
assignee: []
created_date: '2026-12-29T10:55:30Z'
updated_date: '2026-12-29T19:45:14Z'
field_updated_at:
  content: '2026-12-29T19:45:14.982Z'
labels:
  - i18n
  - docs
milestone: 2.1.0
dependencies: []
priority: high
type: feature
ordinal: 3885000
workflow_history:
  - at: '2026-12-29T10:55:46Z'
    status: To Do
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
- [ ] #1 Phase 1: the firmware-country gaps pl and fr get all 4 pages each (index, faq, flash, sat-vs-vtherm), a flag, a language dropdown entry, hreflang and sitemap entries; check_site passes.
- [ ] #2 Phase 2: the remaining EU languages es, pt, cs, sk, sl, hr, hu, ro, bg, da, sv, fi, et, lv, lt, mt, ga get all 4 pages each, machine-translated first and labelled as machine translation (like de/it today), each with a native-review follow-up per language.
- [ ] #3 Maintenance-friendly approach: either a template plus per-language string files plus generator in the site repo, or documented per-language files; the recommendation is the generator so 24 languages x 4 pages stay in sync from one English source, with a check that every language has all pages and no stale source.
- [ ] #4 hreflang links between all languages and sitemap entries for every language page.
- [ ] #5 Flags for every language following the existing assets/flags pattern (gb for en, gr for el as today).
- [ ] #6 check_site passes on the whole site.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
